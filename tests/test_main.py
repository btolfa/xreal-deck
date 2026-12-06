import asyncio
import logging
import os
import sys
import tempfile
import types
import unittest
from typing import Any

import xreal_one as x
from fake_glasses import FakeGlasses, response

events: list[tuple[Any, ...]] = []


async def _emit(event: str, *args: Any) -> None:
    events.append((event, *args))


decky: Any = types.ModuleType("decky")
decky.logger = logging.getLogger("decky")
decky.emit = _emit
decky.DECKY_PLUGIN_SETTINGS_DIR = ""
sys.modules["decky"] = decky

import main


def read(path: str) -> str:
    with open(path) as f:
        return f.read()


def write_file(path: str, text: str) -> None:
    with open(path, "w") as f:
        f.write(text)


VERSION = response(b"\x12\x05" + b"1.8.1")
ID = response(b"\x12\x03" + b"abc")


class Base(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.dir = tempfile.TemporaryDirectory()
        decky.DECKY_PLUGIN_SETTINGS_DIR = self.dir.name
        events.clear()
        self.g = await FakeGlasses().__aenter__()
        self.g.answers.update({x.Op.GET_VERSION: VERSION, x.Op.GET_ID: ID})
        self.g.answers[x.Op.GET_SPATIAL_MODE] = response(b"\x10\x01")  # follow
        self.g.answers[x.Op.GET_STABILIZER] = response(b"\x10\x01")
        self.g.answers[x.Op.GET_BRIGHTNESS] = response(b"\x10\x06")
        self.g.answers[x.Op.GET_DIMMER] = response(b"\x10\x02")  # theatre
        self.p = main.Plugin()
        self.p.host, self.p.port, self.p.timeout_s = "127.0.0.1", self.g.port, 0.2

    async def asyncTearDown(self) -> None:
        if self.p.client:
            await self.p.client.close()
        await self.g.__aexit__()
        self.dir.cleanup()

    def sent(self) -> list[int]:
        return [m for m, _ in self.g.requests if m not in (x.Op.GET_VERSION, x.Op.GET_ID)]


class GlassesControl(Base):
    async def test_state_then_unplug(self) -> None:
        state = await self.p.get_state()
        self.assertEqual(
            state,
            {
                "connected": True,
                "version": "1.8.1",
                "id": "abc",
                "brightness": 6,
                "dimmer": "theatre",
                "spatial_mode": "follow",
                "stabilizer": True,
            },
        )
        self.g.drop()
        for _ in range(50):
            if events:
                break
            await asyncio.sleep(0.01)
        self.assertEqual(events, [("connection", False)])
        self.assertIsNone(self.p.client)

    async def test_not_connected(self) -> None:
        port = self.g.port
        await self.g.__aexit__()
        self.g = await FakeGlasses().__aenter__()  # for tearDown
        self.p.port = port
        self.assertEqual(await self.p.get_state(), {"connected": False})
        self.assertEqual(await self.p.set_brightness(3), {"ok": False, "error": "not connected"})

    async def test_set_accept_reject_timeout(self) -> None:
        await self.p.get_state()
        self.assertEqual(await self.p.set_brightness(6), {"ok": True})
        self.g.answers[x.Op.SET_DIMMER] = response(bytes.fromhex("08914e"))
        self.assertEqual(
            await self.p.set_dimmer("shade"), {"ok": False, "error": "rejected by the glasses (status 10001)"}
        )
        self.g.answers[x.Op.SET_STABILIZER] = None
        self.assertEqual(await self.p.set_stabilizer(False), {"ok": False, "error": "no answer from the glasses"})
        self.assertEqual(self.sent().count(x.Op.SET_DIMMER), 1)  # no retry


class Profiles(Base):
    async def test_builtins_and_save_current(self) -> None:
        names = [p["name"] for p in (await self.p.list_profiles())["profiles"]]
        self.assertEqual(names, ["XRGaming", "Native"])
        self.assertEqual(await self.p.save_current_profile("Movie"), {"ok": True})
        movie = (await self.p.list_profiles())["profiles"][2]
        settings = {"dimmer": "theatre", "brightness": 6, "stabilizer": True, "spatial_mode": "follow"}
        self.assertEqual(movie, {"name": "Movie", "settings": settings, "builtin": False})

    async def test_duplicate_delete_builtin(self) -> None:
        await self.p.save_current_profile("Movie")
        self.assertFalse((await self.p.save_current_profile("Movie"))["ok"])
        self.assertFalse((await self.p.save_current_profile("Native"))["ok"])
        self.assertFalse((await self.p.delete_profile("XRGaming"))["ok"])
        self.assertEqual(await self.p.delete_profile("Movie"), {"ok": True})
        self.assertEqual(len((await main.Plugin().list_profiles())["profiles"]), 2)  # fresh instance reads the file

    async def test_overwrite(self) -> None:
        await self.p.save_current_profile("Movie")
        self.g.answers[x.Op.GET_BRIGHTNESS] = response(b"\x10\x03")
        self.assertEqual(await self.p.save_current_profile("Movie", True), {"ok": True})
        self.assertEqual((await self.p.list_profiles())["profiles"][2]["settings"]["brightness"], 3)
        self.assertFalse((await self.p.save_current_profile("Native", True))["ok"])
        self.assertFalse((await self.p.save_current_profile("Gone", True))["ok"])

    async def test_corrupt_file_reported_not_overwritten(self) -> None:
        path = os.path.join(self.dir.name, "profiles.json")
        write_file(path, "{broken")
        self.assertIn("error", await self.p.list_profiles())
        self.assertFalse((await self.p.save_current_profile("Movie"))["ok"])
        self.assertEqual(read(path), "{broken")

    async def test_apply_all(self) -> None:
        await self.p.get_state()
        self.assertEqual(
            await self.p.apply_profile("XRGaming"), {"applied": ["stabilizer", "spatial_mode"], "failed": None}
        )
        self.assertEqual(self.sent()[-2:], [x.Op.SET_STABILIZER, x.Op.SET_SPATIAL_MODE])

    async def test_apply_stops_at_rejection(self) -> None:
        await self.p.get_state()
        self.g.answers[x.Op.SET_STABILIZER] = response(bytes.fromhex("08914e"))
        result = await self.p.apply_profile("XRGaming")
        self.assertEqual(result["applied"], [])
        self.assertEqual(result["failed"]["setting"], "stabilizer")
        self.assertNotIn(x.Op.SET_SPATIAL_MODE, self.sent())

    async def test_partial_profile_order(self) -> None:
        await self.p.get_state()
        self.p._store({"All": {"spatial_mode": "anchor", "brightness": 7, "dimmer": "clear", "stabilizer": True}})
        self.assertEqual((await self.p.apply_profile("All"))["failed"], None)
        sets = self.sent()[-4:]
        self.assertEqual(sets, [x.Op.SET_DIMMER, x.Op.SET_BRIGHTNESS, x.Op.SET_STABILIZER, x.Op.SET_SPATIAL_MODE])
        before = len(self.g.requests)
        await self.p.apply_profile("Native")
        self.assertEqual([m for m, _ in self.g.requests[before:]], [x.Op.SET_SPATIAL_MODE])

    async def test_uninstall_removes_file(self) -> None:
        await self.p.save_current_profile("Movie")
        await self.p._uninstall()
        self.assertEqual(os.listdir(self.dir.name), [])


if __name__ == "__main__":
    unittest.main()
