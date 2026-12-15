"""Native Home Assistant entity for the Frahm 4500 IoT."""

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import FrahmConfigEntry, FrahmCoordinator
from .const import (
    CONF_DEVICE_ID,
    DOMAIN,
    DP_EQ_NEXT,
    DP_MUTE_TOGGLE,
    DP_STANDBY,
    DP_WAKE,
    SELECTABLE_SOURCES,
    SOURCE_FLAGS,
)
from .volume import MAX_VOLUME


async def async_setup_entry(
    hass: HomeAssistant, entry: FrahmConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Register the configured amplifier."""
    async_add_entities([FrahmAmplifier(entry.runtime_data, entry.data[CONF_DEVICE_ID])])


class FrahmAmplifier(CoordinatorEntity[FrahmCoordinator], MediaPlayerEntity):
    """Expose verified power, source, and volume controls."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_has_entity_name = True
    _attr_name = None
    _attr_source_list = list(SELECTABLE_SOURCES)
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.SELECT_SOURCE
    )

    def __init__(self, coordinator: FrahmCoordinator, device_id: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = device_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name="Frahm 4500 IoT",
            manufacturer="Frahm",
            model="SLIM IoT 4500",
        )

    @property
    def state(self) -> MediaPlayerState:
        return MediaPlayerState.OFF if self.coordinator.data[str(DP_STANDBY)] else MediaPlayerState.ON

    @property
    def source(self) -> str | None:
        return self.coordinator.source

    @property
    def volume_level(self) -> float | None:
        level = self.coordinator.volume.level
        return level / MAX_VOLUME if level is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        volume = self.coordinator.volume
        return {
            "frahm_volume_estimate": volume.level,
            "frahm_volume_limit": volume.limit,
            "frahm_volume_delay_ms": volume.delay_ms,
            "frahm_mute_toggle": True,
            "frahm_eq_cycle": True,
        }

    async def async_turn_on(self) -> None:
        async with self.coordinator.volume.lock:
            await self.coordinator.async_command(DP_WAKE, True)

    async def async_turn_off(self) -> None:
        async with self.coordinator.volume.lock:
            await self.coordinator.async_command(DP_STANDBY, False)

    async def async_volume_up(self) -> None:
        await self._async_move_volume(direction=1)

    async def async_toggle_mute(self) -> None:
        """Send the verified mute button command without claiming a mute state."""
        async with self.coordinator.volume.lock:
            if not self.available or self.state == MediaPlayerState.OFF:
                raise ServiceValidationError("Turn on the amplifier before toggling mute.")
            await self.coordinator.async_command(DP_MUTE_TOGGLE, True, refresh=False)

    async def async_cycle_eq(self) -> None:
        """Advance the amplifier's EQ preset by one position."""
        async with self.coordinator.volume.lock:
            if not self.available or self.state == MediaPlayerState.OFF:
                raise ServiceValidationError("Turn on the amplifier before changing EQ.")
            await self.coordinator.async_command(DP_EQ_NEXT, True, refresh=False)

    async def async_volume_down(self) -> None:
        await self._async_move_volume(direction=-1)

    async def async_set_volume_level(self, volume: float) -> None:
        await self._async_move_volume(target=round(volume * MAX_VOLUME))

    async def _async_move_volume(self, **kwargs) -> None:
        if not self.available or self.state == MediaPlayerState.OFF:
            raise ServiceValidationError("Turn on the amplifier before changing volume.")
        try:
            await self.coordinator.volume.move(self._async_volume_step, self.async_write_ha_state, **kwargs)
        finally:
            if not self.coordinator.event_mode:
                await self.coordinator.async_request_refresh()

    async def _async_volume_step(self, dp: int) -> None:
        if not self.available or self.state == MediaPlayerState.OFF:
            raise ServiceValidationError("The amplifier is no longer on and reachable.")
        await self.coordinator.async_command(dp, True, refresh=False)

    async def async_synchronize_volume(self, level: int) -> None:
        if not 0 <= level <= MAX_VOLUME:
            raise ServiceValidationError("Enter a volume from 0 to 30.")
        await self.coordinator.volume.synchronize(level)
        self.async_write_ha_state()

    async def async_invalidate_volume(self) -> None:
        await self.coordinator.volume.synchronize(None)
        self.async_write_ha_state()

    async def async_configure_volume(self, limit: int, delay_ms: int) -> None:
        if not 1 <= limit <= MAX_VOLUME or not 100 <= delay_ms <= 2000:
            raise ServiceValidationError("Enter a limit from 1 to 30 and a delay from 100 to 2000 ms.")
        await self.coordinator.volume.settings(limit, delay_ms)
        self.async_write_ha_state()

    async def async_select_source(self, source: str) -> None:
        if source not in SELECTABLE_SOURCES:
            raise ServiceValidationError(f"Unsupported Frahm input: {source}")
        async with self.coordinator.volume.lock:
            await self.coordinator.async_command(SOURCE_FLAGS[source], True)
