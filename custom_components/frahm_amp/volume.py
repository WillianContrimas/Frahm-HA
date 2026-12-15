"""Persisted, serialized volume estimates for relative-only hardware."""

import asyncio
from collections.abc import Awaitable, Callable
from time import monotonic

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store

from .const import DP_VOLUME_DOWN, DP_VOLUME_UP

MAX_VOLUME = 30


class FrahmVolume:
    """Track acknowledged commands against a manually established reference."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self.lock = asyncio.Lock()
        self.level: int | None = None
        self.limit = MAX_VOLUME
        self.delay_ms = 200
        self._last_command = 0.0

    async def load(self) -> None:
        data = await self.store.async_load() or {}
        level = data.get("level")
        if type(level) is int and 0 <= level <= MAX_VOLUME:
            self.level = level
        self.limit = data.get("limit", MAX_VOLUME)
        self.delay_ms = data.get("delay_ms", 200)

    async def _save(self, level: int | None) -> None:
        await self.store.async_save({
            "level": level, "limit": self.limit, "delay_ms": self.delay_ms,
        })

    async def synchronize(self, level: int | None) -> None:
        async with self.lock:
            self.level = level
            await self._save(level)

    async def settings(self, limit: int, delay_ms: int) -> None:
        async with self.lock:
            self.limit, self.delay_ms = limit, delay_ms
            await self._save(self.level)

    async def move(
        self,
        send: Callable[[int], Awaitable[None]],
        publish: Callable[[], None],
        *,
        target: int | None = None,
        direction: int = 0,
    ) -> None:
        async with self.lock:
            if target is not None:
                if self.level is None:
                    raise ServiceValidationError("Synchronize the amplifier volume first.")
                if target > self.limit:
                    raise ServiceValidationError("The requested volume exceeds the configured limit.")
                delta = target - self.level
                direction, count = (1 if delta > 0 else -1), abs(delta)
            else:
                if direction < 0 and self.level == 0:
                    raise ServiceValidationError(
                        "The volume estimate is at zero. If the amplifier is louder, synchronize or clear the estimate."
                    )
                count = 1
                if direction > 0 and (
                    (self.level is None and self.limit < MAX_VOLUME)
                    or (self.level is not None and self.level >= self.limit)
                ):
                    raise ServiceValidationError("Volume up is blocked by the configured limit.")

            for _ in range(count):
                try:
                    await self._step(send, direction)
                finally:
                    publish()

    async def _step(self, send: Callable[[int], Awaitable[None]], direction: int) -> None:
        remaining = self.delay_ms / 1000 - (monotonic() - self._last_command)
        if remaining > 0:
            await asyncio.sleep(remaining)
        prior = self.level
        # Persist uncertainty before sending so an interrupted restart cannot restore a stale estimate.
        if prior is not None:
            await self._save(None)
        try:
            await send(DP_VOLUME_UP if direction > 0 else DP_VOLUME_DOWN)
            if prior is not None:
                level = max(0, min(MAX_VOLUME, prior + direction))
                await self._save(level)
                self.level = level
        except (Exception, asyncio.CancelledError):
            self.level = None
            raise
        finally:
            self._last_command = monotonic()
