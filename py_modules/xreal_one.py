"""Client for the XREAL One control channel (TCP 52999).

The protocol is unofficial; docs/protocol.md holds the wire format, the allow-list and its sources. Only the named
operations below reach the wire: there is deliberately no public way to send an arbitrary msg_id.
"""

import asyncio
import contextlib
import logging
import socket
import struct
import sys
from collections.abc import Callable
from enum import IntEnum

HOST = "169.254.2.1"
PORT = 52999
TIMEOUT = 2.0

log = logging.getLogger(__name__)

_HEADER = struct.Struct(">HI")  # msg_id, length of everything after this field
_TXID = struct.Struct(">I")
_REQUEST_BIT = 0x80000000
GET_BODY = b"\x18\x00"


class Op(IntEnum):
    """The allow-list (docs/protocol.md)."""

    GET_VERSION = 0x271D
    GET_ID = 0x2729
    GET_BRIGHTNESS = 0x271B
    SET_BRIGHTNESS = 0x271C
    GET_DIMMER = 0x2726
    SET_DIMMER = 0x2727
    SET_SPATIAL_MODE = 0x282C
    GET_SPATIAL_MODE = 0x28B5
    GET_STABILIZER = 0x28A6
    SET_STABILIZER = 0x28A7


class Dimmer(IntEnum):
    CLEAR = 0
    SHADE = 1
    THEATRE = 2


class SpatialMode(IntEnum):
    ANCHOR = 0
    FOLLOW = 1
    SIDE_VIEW = 2
    ULTRAWIDE = 3


class XrealError(Exception):
    pass


class ProtocolError(XrealError):
    pass


class Rejected(XrealError):
    def __init__(self, op: Op, status: int) -> None:
        super().__init__(f"glasses rejected {op.name}: status {status}")
        self.status = status


class Timeout(XrealError):
    pass


class ConnectionClosed(XrealError):
    pass


# --- body codec -------------------------------------------------------------


def encode_varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("varint must be >= 0")
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _read_varint(buf: bytes, i: int) -> tuple[int, int]:
    result = shift = 0
    while True:
        if i >= len(buf):
            raise ProtocolError(f"truncated varint in {buf.hex()}")
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, i
        shift += 7
        if shift > 63:
            raise ProtocolError(f"varint too long in {buf.hex()}")


def decode_fields(buf: bytes) -> dict[int, int | bytes | float]:
    """Decode one protobuf message; a repeated field keeps its last value."""
    fields: dict[int, int | bytes | float] = {}
    i = 0
    while i < len(buf):
        key, i = _read_varint(buf, i)
        number, wire = key >> 3, key & 7
        if wire == 0:
            fields[number], i = _read_varint(buf, i)
        elif wire == 2:
            n, i = _read_varint(buf, i)
            if i + n > len(buf):
                raise ProtocolError(f"truncated field {number} in {buf.hex()}")
            fields[number], i = buf[i : i + n], i + n
        elif wire == 5:
            if i + 4 > len(buf):
                raise ProtocolError(f"truncated f32 field {number} in {buf.hex()}")
            (fields[number],), i = struct.unpack_from("<f", buf, i), i + 4
        else:
            raise ProtocolError(f"unsupported wire type {wire} in {buf.hex()}")
    return fields


def set_int_body(value: int) -> bytes:
    inner = b"\x08" + encode_varint(value)
    return b"\x1a" + encode_varint(len(inner)) + inner


def parse_response(op: Op, payload: bytes) -> dict[int, int | bytes | float]:
    """Unwrap `22 <len> <nested>`; raise Rejected on a non-zero status (field 1, absent means 0)."""
    nested = decode_fields(payload).get(4)
    if not isinstance(nested, bytes):
        raise ProtocolError(f"{op.name}: no response field in {payload.hex()}")
    fields = decode_fields(nested)
    status = fields.get(1, 0)
    if status != 0:
        raise Rejected(op, int(status))
    return fields


def encode_frame(msg_id: int, txid: int, body: bytes) -> bytes:
    return _HEADER.pack(msg_id, len(body) + 4) + _TXID.pack(txid | _REQUEST_BIT) + body


# --- client -----------------------------------------------------------------


class XrealOne:
    """One connection to the control channel; a reader task matches answers to requests by (msg_id, txid)."""

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        *,
        timeout_s: float = TIMEOUT,
        on_close: Callable[[], None] | None = None,
        on_frame: Callable[[str, bytes], None] | None = None,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._timeout = timeout_s
        self._on_close = on_close
        self._on_frame = on_frame
        self._pending: dict[tuple[int, int], asyncio.Future[bytes]] = {}
        self._txid = 0
        self._closed = False
        self._task = asyncio.create_task(self._read_loop())

    @classmethod
    async def connect(
        cls,
        host: str = HOST,
        port: int = PORT,
        *,
        timeout_s: float = TIMEOUT,
        on_close: Callable[[], None] | None = None,
        on_frame: Callable[[str, bytes], None] | None = None,
    ) -> XrealOne:
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout_s)
        except TimeoutError as e:
            raise Timeout(f"no connection to {host}:{port} within {timeout_s} s") from e
        except OSError as e:
            raise ConnectionClosed(f"cannot connect to {host}:{port}: {e}") from e
        # Unplugging the glasses removes the link without a FIN, so only keepalive notices the drop (~3 s).
        sock = writer.get_extra_info("socket")
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        idle = socket.TCP_KEEPIDLE if sys.platform == "linux" else socket.TCP_KEEPALIVE
        for opt in (idle, socket.TCP_KEEPINTVL):
            sock.setsockopt(socket.IPPROTO_TCP, opt, 1)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 2)
        return cls(reader, writer, timeout_s=timeout_s, on_close=on_close, on_frame=on_frame)

    @property
    def closed(self) -> bool:
        return self._closed

    async def close(self) -> None:
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task

    # named operations: the only way to reach the wire

    async def get_version(self) -> str:
        return await self._get_str(Op.GET_VERSION)

    async def get_id(self) -> str:
        return await self._get_str(Op.GET_ID)

    async def get_brightness(self) -> int:
        return await self._get_int(Op.GET_BRIGHTNESS)

    async def get_dimmer(self) -> Dimmer:
        return Dimmer(await self._get_int(Op.GET_DIMMER))

    async def get_spatial_mode(self) -> SpatialMode:
        return SpatialMode(await self._get_int(Op.GET_SPATIAL_MODE))

    async def get_stabilizer(self) -> bool:
        return bool(await self._get_int(Op.GET_STABILIZER))

    async def set_brightness(self, level: int) -> None:
        if level not in range(10):
            raise ValueError("brightness must be 0..9")
        await self._request(Op.SET_BRIGHTNESS, set_int_body(level))

    async def set_dimmer(self, level: Dimmer) -> None:
        await self._request(Op.SET_DIMMER, set_int_body(Dimmer(level)))

    async def set_spatial_mode(self, mode: SpatialMode) -> None:
        await self._request(Op.SET_SPATIAL_MODE, set_int_body(SpatialMode(mode)))

    async def set_stabilizer(self, on: bool) -> None:
        await self._request(Op.SET_STABILIZER, set_int_body(int(on)))

    # transport

    async def _get_str(self, op: Op) -> str:
        value = (await self._request(op, GET_BODY)).get(2, b"")
        if not isinstance(value, bytes):
            raise ProtocolError(f"{op.name}: expected a string, got {value!r}")
        return value.decode()

    async def _get_int(self, op: Op) -> int:
        value = (await self._request(op, GET_BODY)).get(2, 0)  # proto3 leaves out a value of 0
        if not isinstance(value, int):
            raise ProtocolError(f"{op.name}: expected a number, got {value!r}")
        return value

    async def _request(self, op: Op, body: bytes) -> dict[int, int | bytes | float]:
        if self._closed:
            raise ConnectionClosed("not connected")
        self._txid = self._txid % 0x7FFFFFFF + 1
        key = (int(op), self._txid)
        fut: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()
        self._pending[key] = fut
        frame = encode_frame(op, self._txid, body)
        try:
            if self._on_frame:
                self._on_frame("tx", frame)
            self._writer.write(frame)
            await self._writer.drain()
            payload = await asyncio.wait_for(fut, self._timeout)
        except TimeoutError as e:
            raise Timeout(f"{op.name}: no answer within {self._timeout} s") from e
        except OSError as e:
            raise ConnectionClosed(f"{op.name}: {e}") from e
        finally:
            self._pending.pop(key, None)
        return parse_response(op, payload)

    async def _read_loop(self) -> None:
        reason: BaseException = ConnectionClosed("closed")
        try:
            while True:
                header = await self._reader.readexactly(_HEADER.size)
                msg_id, length = _HEADER.unpack(header)
                body = await self._reader.readexactly(length)
                if self._on_frame:
                    self._on_frame("rx", header + body)
                fut = None
                if length >= _TXID.size:
                    (txid,) = _TXID.unpack_from(body)
                    fut = self._pending.get((msg_id, txid & ~_REQUEST_BIT))
                if fut is None or fut.done():
                    log.debug("event 0x%04x: %s", msg_id, body.hex())  # unsolicited: key state, temperature, ...
                    continue
                fut.set_result(body[_TXID.size :])
        except asyncio.IncompleteReadError, OSError:
            reason = ConnectionClosed("glasses closed the connection")
        except asyncio.CancelledError:
            pass
        finally:
            self._closed = True
            self._writer.close()
            for fut in self._pending.values():
                if not fut.done():
                    fut.set_exception(reason)
            self._pending.clear()
            if self._on_close:
                self._on_close()


# --- CLI: `python -m xreal_one`, the allow-listed operations only -----------------


def _main() -> None:
    import argparse
    import sys

    p = argparse.ArgumentParser(prog="xreal_one", description="XREAL One control channel, allow-listed operations only")
    p.add_argument("--host", default=HOST)
    p.add_argument("--frames", action="store_true", help="print every frame sent and received to stderr as hex")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("version", help="firmware version")
    sub.add_parser("id", help="device id")
    sub.add_parser("spatial-mode", help="get, or set with a value").add_argument(
        "mode", nargs="?", choices=[m.name.lower() for m in SpatialMode]
    )
    sub.add_parser("stabilizer", help="get, or set with a value").add_argument(
        "state", nargs="?", choices=["on", "off"]
    )
    sub.add_parser("brightness", help="get, or set 0-9").add_argument("level", nargs="?", type=int, choices=range(10))
    sub.add_parser("dimmer", help="get, or set with a value").add_argument(
        "level", nargs="?", choices=[d.name.lower() for d in Dimmer]
    )
    a = p.parse_args()

    def show(direction: str, raw: bytes) -> None:
        print(direction, raw.hex(), file=sys.stderr)

    async def run() -> object:
        c = await XrealOne.connect(a.host, on_frame=show if a.frames else None)
        try:
            match a.cmd:
                case "version":
                    return await c.get_version()
                case "id":
                    return await c.get_id()
                case "spatial-mode" if a.mode is None:
                    return (await c.get_spatial_mode()).name.lower()
                case "spatial-mode":
                    return await c.set_spatial_mode(SpatialMode[a.mode.upper()])
                case "stabilizer" if a.state is None:
                    return "on" if await c.get_stabilizer() else "off"
                case "stabilizer":
                    return await c.set_stabilizer(a.state == "on")
                case "brightness" if a.level is None:
                    return await c.get_brightness()
                case "brightness":
                    return await c.set_brightness(a.level)
                case "dimmer" if a.level is None:
                    return (await c.get_dimmer()).name.lower()
                case "dimmer":
                    return await c.set_dimmer(Dimmer[a.level.upper()])
        finally:
            await c.close()
        raise AssertionError(a.cmd)

    try:
        result = asyncio.run(run())
    except XrealError as e:
        sys.exit(f"error: {e}")
    print("ok" if result is None else result)


if __name__ == "__main__":
    _main()
