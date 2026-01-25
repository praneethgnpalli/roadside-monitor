import asyncio
import json
from typing import Any, AsyncGenerator
from fastapi import Request

_subscribers: set[asyncio.Queue] = set()


def publish(msg: dict[str, Any]) -> None:
    for q in list(_subscribers):
        if q.full():
            continue
        q.put_nowait(msg)


async def event_stream(request: Request) -> AsyncGenerator[bytes, None]:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    _subscribers.add(q)
    try:
        # open stream
        yield b": connected\n\n"
        while True:
            if await request.is_disconnected():
                break
            try:
                msg = await asyncio.wait_for(q.get(), timeout=10.0)
                yield f"data: {json.dumps(msg)}\n\n".encode("utf-8")
            except asyncio.TimeoutError:
                # keepalive
                yield b": keepalive\n\n"
    finally:
        _subscribers.discard(q)
