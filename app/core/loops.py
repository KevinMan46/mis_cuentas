import asyncio
import sys


def event_loop() -> asyncio.AbstractEventLoop:
    if sys.platform == "win32":
        return asyncio.SelectorEventLoop()
    return asyncio.new_event_loop()


def uvicorn_loop(*, use_subprocess: bool = False) -> asyncio.AbstractEventLoop:
    return event_loop()
