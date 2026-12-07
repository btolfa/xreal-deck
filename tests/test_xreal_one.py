import asyncio
import json
import struct
import unittest
from enum import Enum
from pathlib import Path

import xreal_one as x
from fake_glasses import FakeGlasses, frame, response


class Codec(unittest.TestCase):
    # Byte examples from one-xr XrControlCommandParityTest.kt and kevindurb docs/xreal-link-messages.md 13.1.

    def test_request_bodies(self) -> None:
        self.assertEqual(x.GET_BODY, bytes.fromhex("1800"))
        self.assertEqual(x.set_int_body(0), bytes.fromhex("1a020800"))
        self.assertEqual(x.set_int_body(9), bytes.fromhex("1a020809"))
        self.assertEqual(x.set_int_body(128), bytes.fromhex("1a03088001"))

    def test_frame(self) -> None:
        self.assertEqual(x.encode_frame(0x271F, 1, x.GET_BODY), bytes.fromhex("271f00000006800000011800"))

    def test_responses(self) -> None:
        op = x.Op.GET_VERSION
        self.assertEqual(x.parse_response(op, bytes.fromhex("2200")), {})
        self.assertEqual(x.parse_response(op, bytes.fromhex("22020800")), {1: 0})
        self.assertEqual(x.parse_response(op, bytes.fromhex("22021005")), {2: 5})
        self.assertEqual(x.parse_response(op, bytes.fromhex("22091207") + b"oneprox"), {2: b"oneprox"})
        with self.assertRaises(x.Rejected) as cm:
            x.parse_response(op, bytes.fromhex("220308914e"))
        self.assertEqual(cm.exception.status, 10001)
        with self.assertRaises(x.ProtocolError):
            x.parse_response(op, bytes.fromhex("1800"))

    def test_f32_field(self) -> None:
        # GarfDev float setter `1a 05 0d <f32 LE>`, e.g. screen distance 4.0 m
        f32 = bytes.fromhex("0d") + struct.pack("<f", 4.0)
        self.assertEqual(x.decode_fields(bytes.fromhex("1a05") + f32), {3: f32})
        self.assertEqual(x.decode_fields(f32), {1: 4.0})

    def test_truncated(self) -> None:
        with self.assertRaises(x.ProtocolError):
            x.decode_fields(bytes.fromhex("1205ab"))


class Client(unittest.IsolatedAsyncioTestCase):
    async def test_event_between_request_and_answer(self) -> None:
        async with FakeGlasses() as g:
            g.answers[x.Op.GET_VERSION] = response(b"\x12\x05" + b"1.8.1")
            key_event = frame(0x272E, struct.pack("<III", 2, 1, 123) + bytes(52))
            # temperature notification whose first bytes look like txid 1: must not match, msg_id differs
            temperature = frame(0x278A, bytes.fromhex("00000001") + b"\x22\x00")
            g.events_before_answer = [key_event, temperature]
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            self.assertEqual(await c.get_version(), "1.8.1")
            await c.close()

    async def test_getters_and_setters(self) -> None:
        async with FakeGlasses() as g:
            g.answers[x.Op.GET_SPATIAL_MODE] = response()  # proto3: Anchor (0) is left out
            g.answers[x.Op.GET_STABILIZER] = response(b"\x10\x01")
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            self.assertEqual(await c.get_spatial_mode(), x.SpatialMode.ANCHOR)
            self.assertTrue(await c.get_stabilizer())
            await c.set_brightness(6)
            await c.set_dimmer(x.Dimmer.SHADE)
            await c.set_spatial_mode(x.SpatialMode.FOLLOW)
            await c.set_stabilizer(False)
            self.assertEqual(
                g.requests[2:],
                [
                    (x.Op.SET_BRIGHTNESS, bytes.fromhex("1a020806")),
                    (x.Op.SET_DIMMER, bytes.fromhex("1a020801")),
                    (x.Op.SET_SPATIAL_MODE, bytes.fromhex("1a020801")),
                    (x.Op.SET_STABILIZER, bytes.fromhex("1a020800")),
                ],
            )
            with self.assertRaises(ValueError):
                await c.set_brightness(10)
            await c.close()

    async def test_recenter_frame(self) -> None:
        async with FakeGlasses() as g:
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            await c.recenter()
            await c.close()
            self.assertEqual(g.requests, [(0x2827, bytes.fromhex("1a00"))])
        self.assertEqual(x.encode_frame(x.Op.RECENTER, 1, x.ACTION_BODY), bytes.fromhex("282700000006800000011a00"))

    async def test_getters_send_only_getter_ids(self) -> None:
        # a GET body sent to a setter id acts as a set to 0 (0x28A7, docs/protocol.md)
        getters = [n for n in dir(x.XrealOne) if n.startswith("get_")]
        async with FakeGlasses() as g:
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            for name in getters:
                await getattr(c, name)()
            await c.close()
        self.assertEqual(len(g.requests), len(getters))
        for msg_id, body in g.requests:
            self.assertTrue(x.Op(msg_id).name.startswith("GET_"), x.Op(msg_id).name)
            self.assertEqual(body, x.GET_BODY)

    async def test_new_setters(self) -> None:
        async with FakeGlasses() as g:
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            await c.set_colour_temp(8)
            await c.set_ultrawide(True)
            await c.set_aspect_ratio(2)
            await c.set_wear_detection(False)
            await c.set_sleep_level(3)
            with self.assertRaises(ValueError):
                await c.set_colour_temp(9)
            await c.close()
        self.assertEqual(
            g.requests,
            [
                (x.Op.SET_COLOUR_TEMP, bytes.fromhex("1a020808")),
                (x.Op.SET_ULTRAWIDE, bytes.fromhex("1a020801")),
                (x.Op.SET_ASPECT_RATIO, bytes.fromhex("1a020802")),
                (x.Op.SET_WEAR_DETECTION, bytes.fromhex("1a020800")),
                (x.Op.SET_SLEEP_LEVEL, bytes.fromhex("1a020803")),
            ],
        )

    async def test_display_setter_retries_busy(self) -> None:
        busy = response(bytes.fromhex("088927"))  # status 5001
        async with FakeGlasses() as g:
            g.answers[x.Op.SET_SPATIAL_MODE] = [busy, busy]
            g.answers[x.Op.SET_DIMMER] = busy
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            await c.set_spatial_mode(x.SpatialMode.FOLLOW)
            self.assertEqual([op for op, _ in g.requests], [x.Op.SET_SPATIAL_MODE] * 3)
            with self.assertRaises(x.Rejected):  # only display setters retry
                await c.set_dimmer(x.Dimmer.SHADE)
            self.assertEqual(len(g.requests), 4)
            await c.close()

    async def test_display_setter_busy_deadline(self) -> None:
        self.addCleanup(setattr, x, "BUSY_DEADLINE", x.BUSY_DEADLINE)
        x.BUSY_DEADLINE = 0.6
        async with FakeGlasses() as g:
            g.answers[x.Op.SET_ULTRAWIDE] = response(bytes.fromhex("088927"))
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            with self.assertRaises(x.Rejected) as cm:
                await c.set_ultrawide(True)
            self.assertEqual(cm.exception.status, x.BUSY)
            self.assertEqual(len(g.requests), 3)
            await c.close()

    async def test_reject(self) -> None:
        async with FakeGlasses() as g:
            g.answers[x.Op.SET_DIMMER] = response(bytes.fromhex("08914e"))
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            with self.assertRaises(x.Rejected):
                await c.set_dimmer(x.Dimmer.THEATRE)
            await c.close()

    async def test_keepalive(self) -> None:
        async with FakeGlasses() as g:
            c = await x.XrealOne.connect("127.0.0.1", g.port)
            await c.get_version()
            sock = c._writer.get_extra_info("socket")
            self.assertTrue(sock.getsockopt(x.socket.SOL_SOCKET, x.socket.SO_KEEPALIVE))
            self.assertEqual(sock.getsockopt(x.socket.IPPROTO_TCP, x.socket.TCP_KEEPCNT), 2)
            await c.close()

    async def test_connect_refused(self) -> None:
        async with FakeGlasses() as g:
            port = g.port
        with self.assertRaises(x.ConnectionClosed):
            await x.XrealOne.connect("127.0.0.1", port)

    async def test_timeout(self) -> None:
        async with FakeGlasses() as g:
            g.answers[x.Op.GET_ID] = None
            c = await x.XrealOne.connect("127.0.0.1", g.port, timeout_s=0.1)
            with self.assertRaises(x.Timeout):
                await c.get_id()
            await c.close()

    async def test_drop_fails_pending_and_calls_on_close(self) -> None:
        closed = asyncio.Event()
        async with FakeGlasses() as g:
            g.answers[x.Op.GET_ID] = None
            c = await x.XrealOne.connect("127.0.0.1", g.port, on_close=closed.set)
            pending = asyncio.create_task(c.get_id())
            await asyncio.sleep(0.05)
            g.drop()
            with self.assertRaises(x.ConnectionClosed):
                await pending
            await asyncio.wait_for(closed.wait(), 1)
            self.assertTrue(c.closed)
            with self.assertRaises(x.ConnectionClosed):
                await c.get_id()


ENUM_ARGS = {"set_dimmer": x.Dimmer, "set_spatial_mode": x.SpatialMode}


class RecordedFrames(unittest.IsolatedAsyncioTestCase):
    """Replays frames recorded on a One Pro (tests/fixtures): same request bytes, same decoded answer."""

    async def test_replay(self) -> None:
        fixtures = Path(__file__).parent / "fixtures"
        exchanges = [
            ex
            for name in ("one_pro_fw_1.9.1.json", "one_pro_display_settings.json")
            for ex in json.loads((fixtures / name).read_text())["exchanges"]
        ]
        async with FakeGlasses() as g:
            for ex in exchanges:
                with self.subTest(ex["call"], rx=ex["rx"]):
                    tx, rx = bytes.fromhex(ex["tx"]), bytes.fromhex(ex["rx"])
                    msg_id = struct.unpack_from(">H", tx)[0]
                    g.answers[msg_id] = rx[10:]
                    g.requests.clear()
                    c = await x.XrealOne.connect("127.0.0.1", g.port)
                    enum = ENUM_ARGS.get(ex["call"])
                    args = [enum[a.upper()] for a in ex["args"]] if enum else ex["args"]
                    result = await getattr(c, ex["call"])(*args)
                    await c.close()
                    self.assertEqual(x.encode_frame(msg_id, 1, tx[10:]), tx)
                    self.assertEqual(g.requests, [(msg_id, tx[10:])])
                    self.assertEqual(result.name.lower() if isinstance(result, Enum) else result, ex["result"])


if __name__ == "__main__":
    unittest.main()
