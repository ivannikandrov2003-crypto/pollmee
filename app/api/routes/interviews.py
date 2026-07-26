from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import Services, get_services
from app.api.dto.interview import (
    AskQuestionRequest,
    InterviewDTO,
    QuestionRunDTO,
    StartInterviewRequest,
    interview_dto,
    question_dto,
)
from app.core.errors import InterviewNotFoundError

router = APIRouter(prefix="/interviews", tags=["interviews"])
ServicesDep = Annotated[Services, Depends(get_services)]


@router.post("", response_model=InterviewDTO, status_code=status.HTTP_201_CREATED)
async def start_interview(
    payload: StartInterviewRequest, services: ServicesDep
) -> InterviewDTO:
    interview = await services.start_interview.execute(
        payload.respondent_count, seed=payload.seed, task_dir=payload.task_dir
    )
    return interview_dto(interview)


@router.get("", response_model=list[InterviewDTO])
async def list_interviews(services: ServicesDep) -> list[InterviewDTO]:
    return [interview_dto(interview) for interview in await services.storage.list()]


@router.get("/{interview_id}", response_model=InterviewDTO)
async def get_interview(interview_id: str, services: ServicesDep) -> InterviewDTO:
    interview = await services.storage.get(interview_id)
    if interview is None:
        raise InterviewNotFoundError(f"Interview {interview_id} was not found")
    return interview_dto(interview)


@router.post("/{interview_id}/questions", response_model=QuestionRunDTO)
async def ask_question(
    interview_id: str,
    payload: AskQuestionRequest,
    services: ServicesDep,
) -> QuestionRunDTO:
    result = await services.ask_question.execute(interview_id, payload.question.strip())
    return question_dto(result)


@router.post("/{interview_id}/close", response_model=InterviewDTO)
async def close_interview(interview_id: str, services: ServicesDep) -> InterviewDTO:
    interview = await services.storage.get(interview_id)
    if interview is None:
        raise InterviewNotFoundError(f"Interview {interview_id} was not found")
    interview.close()
    await services.storage.save(interview)
    return interview_dto(interview)


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview(interview_id: str, services: ServicesDep) -> Response:
    if await services.storage.get(interview_id) is None:
        raise InterviewNotFoundError(f"Interview {interview_id} was not found")
    await services.storage.delete(interview_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
