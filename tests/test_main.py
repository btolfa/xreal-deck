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
                "ultrawide": "off",
                "stabilizer": True,
                "colour_temp": 0,
                "wear_detection": False,
                "sleep_timer": "30 s",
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

    async def test_state_ultrawide_and_new_getters(self) -> None:
        self.g.answers.update(
            {
                x.Op.GET_SPATIAL_MODE: response(),  # UltraWide is Anchor
                x.Op.GET_ULTRAWIDE: response(b"\x10\x01"),
                x.Op.GET_ASPECT_RATIO: response(b"\x10\x07"),
                x.Op.GET_COLOUR_TEMP: response(b"\x10\x05"),
                x.Op.GET_WEAR_DETECTION: response(b"\x10\x01"),
                x.Op.GET_SLEEP_LEVEL: response(b"\x10\x02"),
            }
        )
        state = await self.p.get_state()
        self.assertEqual(
            {k: state[k] for k in ("spatial_mode", "ultrawide", "colour_temp", "wear_detection", "sleep_timer")},
            {
                "spatial_mode": "anchor",
                "ultrawide": "16:18",
                "colour_temp": 5,
                "wear_detection": True,
                "sleep_timer": "10 min",
            },
        )

    async def test_state_unknown_value_is_an_error(self) -> None:
        for op, value, error in [
            (x.Op.GET_ASPECT_RATIO, 5, "unknown UltraWide format slot 5"),
            (x.Op.GET_SLEEP_LEVEL, 6, "unknown sleep level 6"),
            (x.Op.GET_COLOUR_TEMP, 9, "unknown colour temperature level 9"),
        ]:
            with self.subTest(op.name):
                self.g.answers[x.Op.GET_ULTRAWIDE] = response(b"\x10\x01")
                self.g.answers[x.Op.GET_ASPECT_RATIO] = response(b"\x10\x03")
                self.g.answers[op] = response(bytes([0x10, value]))
                self.assertEqual((await self.p.get_state())["error"], error)
                self.g.answers.pop(x.Op.GET_COLOUR_TEMP, None)
                self.g.answers.pop(x.Op.GET_SLEEP_LEVEL, None)

    async def test_new_setters_accept_reject_timeout(self) -> None:
        await self.p.get_state()
        calls: list[tuple[x.Op, Any, Any, str | None]] = [
            (x.Op.SET_COLOUR_TEMP, self.p.set_colour_temp, 3, "0803"),
            (x.Op.SET_ASPECT_RATIO, self.p.set_ultrawide, "32:9", "0802"),
            (x.Op.SET_WEAR_DETECTION, self.p.set_wear_detection, False, "0800"),
            (x.Op.SET_SLEEP_LEVEL, self.p.set_sleep_timer, "1 h", "0804"),
            (x.Op.RECENTER, lambda _: self.p.recenter(), None, None),
        ]
        for op, call, value, body in calls:
            with self.subTest(op.name):
                self.assertEqual(await call(value), {"ok": True})
                sent = [b for m, b in self.g.requests if m == op][-1]
                self.assertEqual(
                    sent, x.ACTION_BODY if body is None else bytes.fromhex("1a" + f"{len(body) // 2:02x}" + body)
                )
                self.g.answers[op] = response(bytes.fromhex("08914e"))
                self.assertEqual(await call(value), {"ok": False, "error": "rejected by the glasses (status 10001)"})
                self.g.answers[op] = None
                self.assertEqual(await call(value), {"ok": False, "error": "no answer from the glasses"})
                self.assertEqual(self.sent().count(op), 3)  # one request per call, no retry

    async def test_sets_go_one_at_a_time(self) -> None:
        await self.p.get_state()
        self.g.answers[x.Op.SET_COLOUR_TEMP] = [None, response(), response()]  # the first one times out
        calls = asyncio.gather(*(self.p.set_colour_temp(v) for v in (5, 4, 3)))
        await asyncio.sleep(0.1)
        self.assertEqual(self.sent().count(x.Op.SET_COLOUR_TEMP), 1)  # the others wait for the first
        results = await calls
        self.assertEqual([r["ok"] for r in results], [False, True, True])
        bodies = [b for m, b in self.g.requests if m == x.Op.SET_COLOUR_TEMP]
        self.assertEqual(bodies, [bytes.fromhex(f"1a0208{v:02x}") for v in (5, 4, 3)])

    async def test_state_waits_for_a_set(self) -> None:
        await self.p.get_state()
        self.g.answers[x.Op.SET_COLOUR_TEMP] = None  # times out after 0.2 s
        before = len(self.g.requests)
        await asyncio.gather(self.p.set_colour_temp(3), self.p.get_state())
        ops = [m for m, _ in self.g.requests[before:]]
        self.assertEqual(ops[0], x.Op.SET_COLOUR_TEMP)  # the reads wait until the set is done
        self.assertEqual(len(ops), 1 + 8)

    async def test_ultrawide_on_off(self) -> None:
        await self.p.get_state()
        before = len(self.g.requests)
        # a format enters UltraWide in that format: one display change, no 0x2826 = 1 (it would reset the format)
        self.assertEqual(await self.p.set_ultrawide("21:9"), {"ok": True})
        self.assertEqual(self.g.requests[before:], [(x.Op.SET_ASPECT_RATIO, bytes.fromhex("1a020803"))])
        self.g.answers[x.Op.GET_ULTRAWIDE] = response(b"\x10\x01")
        before = len(self.g.requests)
        self.assertEqual(await self.p.set_ultrawide("off"), {"ok": True})
        self.assertEqual(
            self.g.requests[before:],
            [(x.Op.GET_ULTRAWIDE, x.GET_BODY), (x.Op.SET_ULTRAWIDE, bytes.fromhex("1a020800"))],
        )
        self.g.answers[x.Op.GET_ULTRAWIDE] = response()
        before = len(self.g.requests)
        self.assertEqual(await self.p.set_ultrawide("off"), {"ok": True})
        self.assertEqual([m for m, _ in self.g.requests[before:]], [x.Op.GET_ULTRAWIDE])  # already off

    async def test_spatial_mode_in_ultrawide(self) -> None:
        await self.p.get_state()
        self.g.answers[x.Op.GET_ULTRAWIDE] = response(b"\x10\x01")
        # Anchor: UltraWide is Anchor already, nothing is set
        before = len(self.g.requests)
        self.assertEqual(await self.p.set_spatial_mode("anchor"), {"ok": True})
        self.assertEqual([m for m, _ in self.g.requests[before:]], [x.Op.GET_ULTRAWIDE])
        # Follow: UltraWide off first; the glasses are busy (5001) right after it, then accept
        busy = response(bytes.fromhex("088927"))
        self.g.answers[x.Op.SET_SPATIAL_MODE] = [busy, busy, response()]
        before = len(self.g.requests)
        self.assertEqual(await self.p.set_spatial_mode("follow"), {"ok": True})
        self.assertEqual(
            [m for m, _ in self.g.requests[before:]],
            [x.Op.GET_ULTRAWIDE, x.Op.SET_ULTRAWIDE] + [x.Op.SET_SPATIAL_MODE] * 3,
        )
        self.assertEqual(self.g.requests[before + 1][1], bytes.fromhex("1a020800"))


class Profiles(Base):
    async def test_builtins_and_save_current(self) -> None:
        names = [p["name"] for p in (await self.p.list_profiles())["profiles"]]
        self.assertEqual(names, ["XRGaming", "Native"])
        self.assertEqual(await self.p.save_current_profile("Movie"), {"ok": True})
        movie = (await self.p.list_profiles())["profiles"][2]
        settings = {
            "dimmer": "theatre",
            "brightness": 6,
            "colour_temp": 0,
            "stabilizer": True,
            "spatial_mode": "follow",
            "ultrawide": "off",
        }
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
        self.assertEqual(self.sent()[-3:], [x.Op.SET_STABILIZER, x.Op.GET_ULTRAWIDE, x.Op.SET_SPATIAL_MODE])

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
        sets = [m for m in self.sent()[-5:] if m != x.Op.GET_ULTRAWIDE]
        self.assertEqual(sets, [x.Op.SET_DIMMER, x.Op.SET_BRIGHTNESS, x.Op.SET_STABILIZER, x.Op.SET_SPATIAL_MODE])
        before = len(self.g.requests)
        await self.p.apply_profile("Native")
        self.assertEqual([m for m, _ in self.g.requests[before:]], [x.Op.GET_ULTRAWIDE, x.Op.SET_SPATIAL_MODE])

    async def test_new_keys_order_and_validation(self) -> None:
        await self.p.get_state()
        self.p._store({"Wide": {"ultrawide": "32:9", "spatial_mode": "anchor", "colour_temp": 2, "dimmer": "clear"}})
        before = len(self.g.requests)
        result = await self.p.apply_profile("Wide")
        self.assertEqual(result, {"applied": ["dimmer", "colour_temp", "spatial_mode", "ultrawide"], "failed": None})
        sets = [m for m, _ in self.g.requests[before:] if m != x.Op.GET_ULTRAWIDE]
        self.assertEqual(sets, [x.Op.SET_DIMMER, x.Op.SET_COLOUR_TEMP, x.Op.SET_SPATIAL_MODE, x.Op.SET_ASPECT_RATIO])
        self.assertTrue(main._valid({"ultrawide": "32:9"}))
        self.assertTrue(main._valid({"ultrawide": "off", "spatial_mode": "follow"}))
        self.assertFalse(main._valid({"ultrawide": "32:9", "spatial_mode": "follow"}))  # UltraWide is Anchor only
        self.assertFalse(main._valid({"ultrawide": "4:3"}))
        self.assertFalse(main._valid({"spatial_mode": "ultrawide"}))
        self.assertFalse(main._valid({"colour_temp": 9}))

    async def test_save_current_with_new_keys(self) -> None:
        self.g.answers[x.Op.GET_COLOUR_TEMP] = response(b"\x10\x05")
        await self.p.save_current_profile("Follow")
        self.g.answers[x.Op.GET_SPATIAL_MODE] = response()
        self.g.answers[x.Op.GET_ULTRAWIDE] = response(b"\x10\x01")
        self.g.answers[x.Op.GET_ASPECT_RATIO] = response(b"\x10\x02")
        await self.p.save_current_profile("Wide")
        saved = {p["name"]: p["settings"] for p in (await self.p.list_profiles())["profiles"]}
        base = {"dimmer": "theatre", "brightness": 6, "colour_temp": 5, "stabilizer": True}
        self.assertEqual(saved["Follow"], {**base, "spatial_mode": "follow", "ultrawide": "off"})
        self.assertEqual(saved["Wide"], {**base, "spatial_mode": "anchor", "ultrawide": "32:9"})

    async def test_profiles_from_previous_version_load(self) -> None:
        old = '{"Movie": {"dimmer": "theatre", "brightness": 6, "stabilizer": true, "spatial_mode": "follow"}}'
        write_file(os.path.join(self.dir.name, "profiles.json"), old)
        result = await self.p.list_profiles()
        self.assertNotIn("error", result)
        self.assertEqual(result["profiles"][2]["name"], "Movie")

    async def test_uninstall_removes_file(self) -> None:
        await self.p.save_current_profile("Movie")
        await self.p._uninstall()
        self.assertEqual(os.listdir(self.dir.name), [])


if __name__ == "__main__":
    unittest.main()
