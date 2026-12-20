"""Read a bounded Server-Sent Events sample for the HTTP load evidence."""
from __future__ import annotations

from typing import BinaryIO


def read_event_ids(response: BinaryIO, count: int = 8) -> list[int]:
    ids: list[int] = []
    while len(ids) < count:
        line = response.readline()
        if not line:
            raise RuntimeError("event stream ended before the expected sample")
        if line.startswith(b"id: "):
            ids.append(int(line[4:]))
        if line.rstrip(b"\r\n") == b"event: recovery":
            while True:
                line = response.readline()
                if not line:
                    raise RuntimeError("event stream ended inside a recovery frame")
                if line in (b"\n", b"\r\n"):
                    return ids
    return ids
