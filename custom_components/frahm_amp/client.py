"""Synchronous Tuya LAN transport. Call from a Home Assistant executor."""

from contextlib import ExitStack
import json
import logging
import select
import socket
from datetime import datetime, timezone
from threading import Event, Lock
from time import monotonic

import tinytuya

from .const import DP_STANDBY

_LOGGER = logging.getLogger(__name__)
_UDP_PORTS = (6666, 6667, 7000)
_DISCOVERY_WINDOW = 12
_DISCOVERY_INTERVAL = 30
_ERRORS = {
    901: "TCP connection failed",
    902: "TCP response timed out",
    904: "invalid Tuya payload",
    905: "device offline or session negotiation failed",
    914: "Tuya key or protocol rejected",
}


def _trace(message: str, *args) -> None:
    if _LOGGER.isEnabledFor(logging.DEBUG):
        _LOGGER.debug("%s " + message, datetime.now(timezone.utc).isoformat(timespec="milliseconds"), *args)


class FrahmError(Exception):
    """A local command or status query failed."""


class _TracedDevice(tinytuya.Device):
    """Log Tuya frame metadata using the pinned TinyTuya transport hooks."""

    def _get_socket(self, renew):
        if self.socket is None or renew:
            _trace("TCP open/session negotiation v3.4")
        return super()._get_socket(renew)

    def _encode_message(self, msg):
        frame = super()._encode_message(msg)
        _trace("TCP TX attempt Tuya cmd=0x%02x bytes=%d", msg.cmd, len(frame))
        return frame

    def _receive(self):
        msg = super()._receive()
        _trace("TCP RX Tuya cmd=0x%02x seq=%d payload_bytes=%d",
               msg.cmd, msg.seqno, len(msg.payload))
        return msg


class FrahmClient:
    """Serialize short-lived sessions and locate the amplifier when its IP changes."""

    def __init__(
        self, host: str, device_id: str, local_key: str, last_host: str | None = None,
        *, persistent: bool = False,
    ) -> None:
        self.host = last_host or host
        self._configured_host = host
        self._device_id = device_id
        self._local_key = local_key
        self._lock = Lock()
        self._closed = Event()
        self._next_discovery = 0.0
        self._persistent = persistent
        self._session: _TracedDevice | None = None
        self._session_host: str | None = None
        self._last_activity = 0.0
        self._pending_updates: dict[str, bool] = {}

    def close(self) -> None:
        """Stop new I/O and wait until the active session is closed."""
        self._closed.set()
        with self._lock:
            self._close_session()
            _LOGGER.debug("LAN transport closed")

    def _close_session(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
            self._session_host = None
            self._pending_updates.clear()
            _LOGGER.debug("Persistent TCP session closed")

    def _exchange(self, host: str, operation: str, *args):
        if self._closed.is_set():
            raise FrahmError("LAN transport is closed")
        started = monotonic()
        device = self._session if self._session_host == host else None
        if device is None:
            self._close_session()
            device = _TracedDevice(
                self._device_id, host, self._local_key, version=3.4, persist=self._persistent,
                connection_timeout=3, connection_retry_limit=1,
                connection_retry_delay=0, send_retry_limit=0,
            )
            if self._persistent:
                self._session, self._session_host = device, host
        success = False
        try:
            if operation == "status":
                result = device.status()
            elif operation == "heartbeat":
                result = device.heartbeat(nowait=True)
            else:
                result = device.set_value(*args)
            self._last_activity = monotonic()
            if isinstance(result, dict) and "Error" in result:
                code = str(result.get("Err", ""))
                if code.isascii() and code.isdecimal() and len(code) == 3:
                    detail = _ERRORS.get(int(code), "Tuya request failed")
                    raise FrahmError(f"{detail} (code {code})")
                raise FrahmError("Tuya request failed")
            if operation == "status":
                dps = result.get("dps") if isinstance(result, dict) else None
                if not isinstance(dps, dict) or type(dps.get(str(DP_STANDBY))) is not bool:
                    raise FrahmError("No valid standby flag in LAN status")
                self._pending_updates.clear()
                success = True
                return dps
            # TinyTuya returns None for an empty ACK.
            if result is not None and not isinstance(result, dict):
                raise FrahmError("Unrecognized command acknowledgement")
            if self._persistent and isinstance(result, dict):
                self._merge_updates(result, self._pending_updates)
            success = True
        except OSError as err:
            raise FrahmError(f"Socket {type(err).__name__}") from None
        finally:
            if not self._persistent:
                device.close()
                _LOGGER.debug("Short-lived TCP session closed")
            elif not success:
                self._close_session()
            _LOGGER.debug("LAN %s finished after %.2f seconds", operation, monotonic() - started)

    def receive_events(self, heartbeat_interval: int) -> dict[str, bool]:
        """Read ready frames only and send a heartbeat after an idle interval."""
        with self._lock:
            device = self._session
            if self._closed.is_set() or device is None or device.socket is None:
                raise FrahmError("Persistent LAN session disconnected")
            updates = self._pending_updates.copy()
            self._pending_updates.clear()
            try:
                for _ in range(16):
                    if not select.select([device.socket], [], [], 0)[0]:
                        break
                    self._read_event(device, updates)
                if monotonic() - self._last_activity >= heartbeat_interval:
                    self._exchange(self.host, "heartbeat")
                    deadline = monotonic() + 3
                    while (remaining := deadline - monotonic()) > 0:
                        if not select.select([device.socket], [], [], remaining)[0]:
                            raise FrahmError("Tuya heartbeat response timed out")
                        if self._read_event(device, updates) == tinytuya.HEART_BEAT:
                            break
                    else:
                        raise FrahmError("Tuya heartbeat response timed out")
            except Exception as err:
                self._close_session()
                if isinstance(err, FrahmError):
                    raise
                raise FrahmError(f"LAN event receive failed ({type(err).__name__})") from None
            return updates

    @staticmethod
    def _read_event(device: _TracedDevice, updates: dict[str, bool]) -> int:
        msg = device._receive()
        if not msg.crc_good:
            raise FrahmError("Invalid Tuya event integrity")
        if msg.cmd != tinytuya.HEART_BEAT and msg.payload:
            FrahmClient._merge_updates(device._process_message(msg), updates)
        return msg.cmd

    @staticmethod
    def _merge_updates(result, updates: dict[str, bool]) -> None:
        dps = result.get("dps") if isinstance(result, dict) else None
        if isinstance(dps, dict):
            updates.update({key: value for key, value in dps.items() if type(value) is bool})

    def _discover(self) -> str | None:
        """Listen for this device's broadcast and use the packet's source address."""
        with ExitStack() as stack:
            listeners = []
            for port in _UDP_PORTS:
                try:
                    with ExitStack() as opening:
                        listener = opening.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        listener.bind(("", port))
                        stack.enter_context(opening.pop_all())
                    listeners.append(listener)
                except OSError as err:
                    _LOGGER.debug("UDP discovery port %d unavailable (errno=%s)", port, err.errno)
            if not listeners:
                return None
            _LOGGER.debug("Listening for matching Tuya broadcasts for up to %d seconds", _DISCOVERY_WINDOW)
            deadline = monotonic() + _DISCOVERY_WINDOW
            while not self._closed.is_set() and (remaining := deadline - monotonic()) > 0:
                readable, _, _ = select.select(listeners, [], [], min(remaining, 1))
                for listener in readable:
                    packet, (address, _) = listener.recvfrom(4096)
                    _trace("UDP RX Tuya discovery bytes=%d", len(packet))
                    try:
                        payload = json.loads(tinytuya.decrypt_udp(packet))
                    except Exception:  # The vendor decoder can reject malformed datagrams in several ways.
                        continue
                    if isinstance(payload, dict) and payload.get("gwId") == self._device_id:
                        _LOGGER.debug("Matching UDP broadcast received. Verifying address over TCP")
                        return address
        _LOGGER.debug("UDP discovery ended without a matching broadcast")
        return None

    def status(self, *, discover: bool = True) -> dict[str, bool]:
        """Try known addresses before listening for a changed DHCP address."""
        with self._lock:
            addresses = tuple(dict.fromkeys((self.host, self._configured_host)))
            for index, host in enumerate(addresses):
                try:
                    data = self._exchange(host, "status")
                except FrahmError as err:
                    failure = str(err)
                    _LOGGER.debug("LAN status via %s address failed: %s", "current" if index == 0 else "configured", failure)
                else:
                    self.host = host
                    return data

            if discover and not self._closed.is_set() and monotonic() >= self._next_discovery:
                try:
                    address = self._discover()
                    if address:
                        data = self._exchange(address, "status")
                        if address != self.host:
                            _LOGGER.info("Recovered amplifier at a different LAN address")
                        self.host = address
                        return data
                except (OSError, FrahmError) as err:
                    _LOGGER.debug("Discovered address could not be verified: %s",
                                  str(err) if isinstance(err, FrahmError) else type(err).__name__)
                finally:
                    self._next_discovery = monotonic() + _DISCOVERY_INTERVAL
            raise FrahmError(failure)

    def write(self, dp: int, value: bool) -> None:
        """Send a command once. Never replay relative volume or wake after failure."""
        with self._lock:
            _LOGGER.debug("Sending LAN command for DP %d", dp)
            self._exchange(self.host, "command", dp, value)
