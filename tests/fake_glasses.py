"""A fake glasses control channel on localhost for tests."""

import asyncio
import struct
from typing import Self

from xreal_one import encode_varint


def frame(msg_id: int, body: bytes) -> bytes:
    return struct.pack(">HI", msg_id, len(body)) + body


def response(nested: bytes = b"") -> bytes:
    return b"\x22" + encode_varint(len(nested)) + nested


class FakeGlasses:
    """Answers every request with `22 00` unless `answers` says otherwise; None means never answer, a list is used up
    one answer per request."""

    def __init__(self) -> None:
        self.answers: dict[int, bytes | list[bytes | None] | None] = {}
        self.events_before_answer: list[bytes] = []
        self.requests: list[tuple[int, bytes]] = []
        self._writers: list[asyncio.StreamWriter] = []
        self.port = 0

    async def __aenter__(self) -> Self:
        self._server = await asyncio.start_server(self._handle, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.drop()
        self._server.close()
        await self._server.wait_closed()

    def drop(self) -> None:
        for w in self._writers:
            w.close()
        self._writers.clear()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._writers.append(writer)
        try:
            while True:
                msg_id, length = struct.unpack(">HI", await reader.readexactly(6))
                body = await reader.readexactly(length)
                (txid,) = struct.unpack_from(">I", body)
                self.requests.append((msg_id, body[4:]))
                answer = self.answers.get(msg_id, response())
                if isinstance(answer, list):
                    answer = answer.pop(0) if answer else response()
                if answer is None:
                    continue
                for event in self.events_before_answer:
                    writer.write(event)
                writer.write(frame(msg_id, struct.pack(">I", txid & 0x7FFFFFFF) + answer))
                await writer.drain()
        except asyncio.IncompleteReadError, ConnectionError:
            writer.close()
