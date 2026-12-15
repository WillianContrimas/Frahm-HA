from __future__ import annotations

import importlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "frahm_amp"
PACKAGE = ModuleType("_frahm_test")
PACKAGE.__path__ = [str(COMPONENT)]
sys.modules[PACKAGE.__name__] = PACKAGE
client = importlib.import_module("_frahm_test.client")

HAS_CORE = importlib.util.find_spec("homeassistant") is not None
if HAS_CORE:
    from homeassistant.exceptions import ServiceValidationError

    volume = importlib.import_module("_frahm_test.volume")
else:
    class ServiceValidationError(Exception):
        pass

    with patch.dict(sys.modules, {
        "homeassistant.exceptions": SimpleNamespace(ServiceValidationError=ServiceValidationError),
        "homeassistant.helpers.storage": SimpleNamespace(Store=object),
    }):
        volume = importlib.import_module("_frahm_test.volume")


class TransportTests(unittest.TestCase):
    def test_poll_reopens_and_rediscovers(self):
        with patch.object(client, "_TracedDevice") as factory:
            dev = factory.return_value
            dev.status.side_effect = [
                {"Err": "902", "Error": "private details"},
                {"dps": {"110": False}},
                {"dps": {"110": True}},
            ]
            frahm = client.FrahmClient("192.0.2.1", "fixture", "fixture")
            with patch.object(frahm, "_discover", return_value="192.0.2.2"):
                self.assertEqual(frahm.status(), {"110": False})
            self.assertEqual(frahm.status(), {"110": True})
            self.assertEqual(frahm.host, "192.0.2.2")
            self.assertEqual(dev.close.call_count, 3)

    def test_persistent_updates_heartbeat_and_timeout(self):
        with patch.object(client, "_TracedDevice") as factory, \
             patch.object(client.select, "select") as ready, \
             patch.object(client, "monotonic", return_value=100) as clock:
            dev = factory.return_value
            dev.status.return_value = {"dps": {"110": False}}
            dev.heartbeat.return_value = None
            dev._process_message.return_value = {"dps": {"124": True}}
            dev._receive.side_effect = [
                SimpleNamespace(cmd=8, crc_good=True, payload=b"update"),
                SimpleNamespace(cmd=9, crc_good=True, payload=b""),
            ]
            idle, readable = ([], [], []), ([dev.socket], [], [])
            ready.side_effect = [readable, idle, idle, readable, idle, idle]
            frahm = client.FrahmClient("192.0.2.1", "fixture", "fixture", persistent=True)
            frahm.status()
            self.assertEqual(frahm.receive_events(12), {"124": True})
            dev.heartbeat.assert_not_called()
            clock.return_value = 113
            self.assertEqual(frahm.receive_events(12), {})
            dev.heartbeat.assert_called_once_with(nowait=True)
            factory.assert_called_once()
            dev.close.assert_not_called()
            clock.return_value = 130
            with self.assertRaisesRegex(client.FrahmError, "heartbeat response timed out"):
                frahm.receive_events(12)
            dev.close.assert_called_once()
            self.assertEqual(frahm.status(), {"110": False})
            self.assertEqual(factory.call_count, 2)
            frahm.close()
            self.assertEqual(dev.close.call_count, 2)

    def test_uncertain_write_has_no_replay_or_secret(self):
        with patch.object(client, "_TracedDevice") as factory:
            dev = factory.return_value
            dev.set_value.return_value = {"Err": "914", "Error": "private details"}
            frahm = client.FrahmClient("192.0.2.1", "fixture", "fixture")
            with self.assertRaises(client.FrahmError) as failure:
                frahm.write(112, True)
            self.assertIn("914", str(failure.exception))
            self.assertNotIn("private", str(failure.exception))
            dev.set_value.assert_called_once_with(112, True)
            self.assertEqual(factory.call_args.kwargs["send_retry_limit"], 0)


class VolumeTests(unittest.IsolatedAsyncioTestCase):
    async def test_relative_steps_sync_and_restore(self):
        store = SimpleNamespace(async_save=AsyncMock(), async_load=AsyncMock())
        vol = volume.FrahmVolume(store)
        vol.delay_ms = 0
        send, publish = AsyncMock(), Mock()
        await vol.move(send, publish, direction=-1)
        self.assertIsNone(vol.level)
        store.async_save.assert_not_awaited()
        await vol.synchronize(12)
        await vol.move(send, publish, target=15)
        self.assertEqual([call.args[0] for call in send.await_args_list], [114, 113, 113, 113])
        restored = volume.FrahmVolume(store)
        store.async_load.return_value = store.async_save.await_args.args[0]
        await restored.load()
        self.assertEqual(restored.level, 15)

    async def test_limit_and_uncertain_delivery(self):
        store = SimpleNamespace(async_save=AsyncMock())
        vol = volume.FrahmVolume(store)
        await vol.synchronize(12)
        await vol.settings(12, 200)
        send = AsyncMock()
        with self.assertRaises(ServiceValidationError):
            await vol.move(send, Mock(), direction=1)
        send.assert_not_awaited()
        send.side_effect = OSError("offline")
        with self.assertRaises(OSError):
            await vol.move(send, Mock(), direction=-1)
        self.assertIsNone(vol.level)
        self.assertIsNone(store.async_save.await_args.args[0]["level"])

    async def test_concurrent_targets_do_not_interleave(self):
        import asyncio

        vol = volume.FrahmVolume(SimpleNamespace(async_save=AsyncMock()))
        vol.delay_ms = 0
        await vol.synchronize(12)
        first_write = asyncio.Event()
        release = asyncio.Event()
        writes = []

        async def send(dp):
            writes.append(dp)
            if len(writes) == 1:
                first_write.set()
                await release.wait()

        up = asyncio.create_task(vol.move(send, Mock(), target=14))
        await first_write.wait()
        down = asyncio.create_task(vol.move(send, Mock(), target=11))
        await asyncio.sleep(0)
        self.assertEqual(writes, [113])
        release.set()
        await asyncio.gather(up, down)
        self.assertEqual(writes, [113, 113, 114, 114, 114])


@unittest.skipUnless(HAS_CORE, "Home Assistant Core is installed by CI")
class HomeAssistantTests(unittest.IsolatedAsyncioTestCase):
    async def test_config_flow_forms_and_validation_path(self):
        from custom_components.frahm_amp import config_flow

        summary = {"host": "192.0.2.1", "device_id": "fixture", "local_key": "fixture"}
        self.assertEqual(config_flow._SCHEMA(summary), summary)
        flow = SimpleNamespace(
            async_set_unique_id=AsyncMock(), _abort_if_unique_id_configured=Mock(),
            async_create_entry=Mock(), async_show_form=Mock(),
            hass=SimpleNamespace(async_add_executor_job=AsyncMock()),
        )
        await config_flow.FrahmConfigFlow.async_step_user(flow)
        self.assertEqual(flow.async_show_form.call_args.kwargs["step_id"], "user")
        await config_flow.FrahmConfigFlow.async_step_user(flow, summary)
        flow.async_set_unique_id.assert_awaited_once_with("fixture")
        self.assertEqual(flow.async_create_entry.call_args.kwargs["data"], summary)

    async def test_bundle_registers_only_the_card(self):
        from custom_components import frahm_amp

        route = AsyncMock()
        hass = SimpleNamespace(http=SimpleNamespace(async_register_static_paths=route))
        with patch.object(frahm_amp, "async_setup_services"):
            self.assertTrue(await frahm_amp.async_setup(hass, {}))
        [config] = route.await_args.args[0]
        self.assertEqual(config.url_path, "/frahm_amp/frahm-amplifier-card.js")
        self.assertTrue(Path(config.path).is_file())
        self.assertFalse(config.cache_headers)


class ReleaseTests(unittest.TestCase):
    def test_package_and_translations(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertEqual(manifest["domain"], COMPONENT.name)
        self.assertTrue((COMPONENT / "frontend/frahm-amplifier-card.js").is_file())
        for name, size in (("icon.png", 256), ("icon@2x.png", 512), ("dark_icon.png", 256), ("dark_icon@2x.png", 512)):
            icon = (COMPONENT / "brand" / name).read_bytes()
            self.assertEqual(icon[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(int.from_bytes(icon[16:20], "big"), size)
            self.assertEqual(int.from_bytes(icon[20:24], "big"), size)
        en, pt = [json.loads((COMPONENT / "translations" / lang).read_text(encoding="utf-8-sig"))
                  for lang in ("en.json", "pt-BR.json")]
        def paths(obj):
            return {key + "." + child for key, value in obj.items() for child in paths(value)} if isinstance(obj, dict) else {""}
        self.assertEqual(paths(en), paths(pt))

    def test_only_verified_source_selectors(self):
        constants = importlib.import_module("_frahm_test.const")
        self.assertEqual(
            {source: constants.SOURCE_FLAGS[source] for source in constants.SELECTABLE_SOURCES},
            {"Bluetooth": 120, "AUX": 124, "Optical": 127, "FM": 121, "USB": 122},
        )
        self.assertEqual(constants.DP_MUTE_TOGGLE, 112)
        self.assertEqual(constants.DP_EQ_NEXT, 129)
