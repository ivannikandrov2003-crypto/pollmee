import asyncio
import copy
from typing import Protocol

from app.core.errors import InterviewNotFoundError, InvalidInterviewStateError
from app.domain.interview import Interview, QuestionRun


class InterviewStorage(Protocol):
    async def save(self, interview: Interview) -> None: ...

    async def get(self, interview_id: str) -> Interview | None: ...

    async def list(self) -> list[Interview]: ...

    async def delete(self, interview_id: str) -> None: ...

    async def append_question(self, interview_id: str, run: QuestionRun) -> None: ...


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

    async def append_question(self, interview_id: str, run: QuestionRun) -> None:
        async with self._lock:
            interview = self._items.get(interview_id)
            if interview is None:
                raise InterviewNotFoundError(f"Interview {interview_id} was not found")
            if interview.status != "active":
                raise InvalidInterviewStateError("Interview is not active")
            interview.add_question(copy.deepcopy(run))
