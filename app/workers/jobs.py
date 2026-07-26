from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class InlineJobRunner:
    """MVP runner with the same boundary a future queue adapter can implement."""

    async def submit(self, job: Callable[[], Awaitable[Any]]) -> Any:
        return await job()
