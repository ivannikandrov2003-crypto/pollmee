import asyncio
import copy
from typing import Protocol

from app.domain.interview import Interview


class InterviewStorage(Protocol):
    async def save(self, interview: Interview) -> None: ...

    async def get(self, interview_id: str) -> Interview | None: ...

    async def list(self) -> list[Interview]: ...

    async def delete(self, interview_id: str) -> None: ...


class MemoryInterviewStorage:
    def __init__(self) -> None:
        self._items: dict[str, Interview] = {}
        self._lock = asyncio.Lock()

    async def save(self, interview: Interview) -> None:
        async with self._lock:
            self._items[interview.id] = copy.deepcopy(interview)

    async def get(self, interview_id: str) -> Interview | None:
        async with self._lock:
            item = self._items.get(interview_id)
            return copy.deepcopy(item) if item else None

    async def list(self) -> list[Interview]:
        async with self._lock:
            items = sorted(
                self._items.values(),
                key=lambda interview: interview.updated_at,
                reverse=True,
            )
            return copy.deepcopy(items)

    async def delete(self, interview_id: str) -> None:
        async with self._lock:
            self._items.pop(interview_id, None)
