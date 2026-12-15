"""Frahm Amplifier integration."""

import asyncio
from datetime import timedelta
import logging
from math import ceil
from pathlib import Path
from time import monotonic
from typing import TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import FrahmClient, FrahmError
from .const import (
    CONF_DEVICE_ID, CONF_EVENT_MODE, CONF_HEARTBEAT_INTERVAL, CONF_LAST_HOST,
    CONF_LOCAL_KEY, CONF_POLL_INTERVAL, DEFAULT_HEARTBEAT_INTERVAL, DOMAIN,
    DP_STANDBY, DP_WAKE, SOURCE_FLAGS,
)
from .services import async_setup_services
from .volume import FrahmVolume

_LOGGER = logging.getLogger(__name__)
_PLATFORMS = [Platform.MEDIA_PLAYER]
_POLL_INTERVAL = 5
_MAX_RETRY_INTERVAL = 60
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register Frahm actions and serve the card bundled with the integration."""
    async_setup_services(hass)
    card = Path(__file__).parent / "frontend" / "frahm-amplifier-card.js"
    await hass.http.async_register_static_paths([
        StaticPathConfig("/frahm_amp/frahm-amplifier-card.js", str(card), cache_headers=False),
    ])
    return True


class FrahmCoordinator(DataUpdateCoordinator[dict[str, bool]]):
    """Poll local state and retain the confirmed source during flag overlap."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.event_mode = entry.options.get(CONF_EVENT_MODE, False)
        self._poll_interval = entry.options.get(
            CONF_POLL_INTERVAL, 0 if self.event_mode else _POLL_INTERVAL,
        )
        if not self.event_mode and not self._poll_interval:
            self._poll_interval = _POLL_INTERVAL
        self._heartbeat_interval = entry.options.get(CONF_HEARTBEAT_INTERVAL, DEFAULT_HEARTBEAT_INTERVAL)
        super().__init__(
            hass, _LOGGER, name=DOMAIN, config_entry=entry,
            update_interval=None if self.event_mode else timedelta(seconds=self._poll_interval),
        )
        self.client = FrahmClient(
            entry.data[CONF_HOST], entry.data[CONF_DEVICE_ID], entry.data[CONF_LOCAL_KEY],
            entry.data.get(CONF_LAST_HOST),
            persistent=self.event_mode,
        )
        self._entry = entry
        self.volume = FrahmVolume(Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.volume"))
        self._failures = 0
        self._next_attempt = 0.0
        self._last_status = 0.0
        self._events_task: asyncio.Task | None = None
        self._io_lock = asyncio.Lock()
        self.source: str | None = None

    async def _async_update_data(self) -> dict[str, bool]:
        if (remaining := self._next_attempt - monotonic()) > 0:
            if not self.event_mode:
                self.update_interval = timedelta(seconds=ceil(remaining) + 1)
            raise UpdateFailed("LAN retry is in backoff")
        try:
            async with self._io_lock:
                data = await self.hass.async_add_executor_job(self.client.status)
        except FrahmError as err:
            self.source = None
            self._failures += 1
            delay = min(_POLL_INTERVAL * 2 ** min(self._failures - 1, 4), _MAX_RETRY_INTERVAL)
            self._next_attempt = monotonic() + delay
            if not self.event_mode:
                self.update_interval = timedelta(seconds=delay)
            _LOGGER.debug("LAN status failure %d: %s. Next attempt in %d seconds", self._failures, err, delay)
            raise UpdateFailed(str(err)) from err

        if self._failures:
            _LOGGER.info("LAN status recovered after %d failed attempts", self._failures)
        self._failures = 0
        self._next_attempt = 0.0
        self._last_status = monotonic()
        if not self.event_mode:
            self.update_interval = timedelta(seconds=self._poll_interval)
        if self.client.host != self._entry.data.get(CONF_LAST_HOST, self._entry.data[CONF_HOST]):
            self.hass.config_entries.async_update_entry(
                self._entry, data={**self._entry.data, CONF_LAST_HOST: self.client.host},
            )

        self._update_source(data)
        return data

    def _update_source(self, data: dict[str, bool]) -> None:
        active = [source for source, dp in SOURCE_FLAGS.items() if data.get(str(dp)) is True]
        if len(active) == 1:
            self.source = active[0]
        elif self.source not in active:
            self.source = None

    async def _async_listen(self) -> None:
        """Check socket readiness without sending traffic between deadlines."""
        while True:
            await asyncio.sleep(0.25)
            if not self.last_update_success:
                if monotonic() >= self._next_attempt:
                    await self.async_refresh()
                continue
            if (
                self._poll_interval and not self._entry.pref_disable_polling
                and monotonic() - self._last_status >= self._poll_interval
            ):
                await self.async_refresh()
                continue
            async with self._io_lock:
                try:
                    updates = await self.hass.async_add_executor_job(
                        self.client.receive_events, self._heartbeat_interval,
                    )
                except FrahmError as err:
                    self.source = None
                    self._next_attempt = monotonic() + _POLL_INTERVAL
                    self.async_set_update_error(UpdateFailed(str(err)))
                    continue
                if updates and any(self.data.get(dp) != value for dp, value in updates.items()):
                    data = {**self.data, **updates}
                    self._update_source(data)
                    self.async_set_updated_data(data)

    def start_events(self) -> None:
        if self.event_mode:
            self._events_task = self._entry.async_create_background_task(
                self.hass, self._async_listen(), "Frahm LAN events",
            )

    async def async_command(self, dp: int, value: bool, *, refresh: bool = True) -> None:
        if not self.last_update_success:
            raise HomeAssistantError("Amplifier is unavailable. LAN recovery is in progress.")
        try:
            async with self._io_lock:
                await self.hass.async_add_executor_job(self.client.write, dp, value)
        except FrahmError as err:
            _LOGGER.debug("LAN command for DP %d failed: %s", dp, err)
            if self.event_mode:
                self._next_attempt = monotonic() + _POLL_INTERVAL
                self.async_set_update_error(UpdateFailed(str(err)))
            elif refresh:
                await self.async_request_refresh()
            raise HomeAssistantError(str(err)) from err
        if refresh and self.event_mode:
            await asyncio.sleep(1)
            if self.last_update_success and not self._command_reported(dp):
                await self.async_request_refresh()
        elif refresh:
            await self.async_request_refresh()

    def _command_reported(self, dp: int) -> bool:
        if dp in (DP_WAKE, DP_STANDBY):
            return self.data.get(str(DP_STANDBY)) is (dp == DP_STANDBY)
        return any(self.source == source for source, flag in SOURCE_FLAGS.items() if flag == dp)

    async def async_shutdown(self) -> None:
        """Cancel scheduled refreshes and drain active LAN work."""
        await super().async_shutdown()
        if self._events_task is not None:
            self._events_task.cancel()
            await asyncio.gather(self._events_task, return_exceptions=True)
            self._events_task = None
        await self.hass.async_add_executor_job(self.client.close)


FrahmConfigEntry: TypeAlias = ConfigEntry[FrahmCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: FrahmConfigEntry) -> bool:
    """Initialize the local connection and media player."""
    coordinator = FrahmCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    await coordinator.volume.load()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, _PLATFORMS)
    coordinator.start_events()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FrahmConfigEntry) -> bool:
    """Unload the amplifier entity."""
    return await hass.config_entries.async_unload_platforms(entry, _PLATFORMS)
