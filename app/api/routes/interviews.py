import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.auth import AccountsDep, ActorDep
from app.api.deps import Services, get_services
from app.api.dto.interview import (
    AnalyticsDTO,
    AnalyticsRequest,
    AskQuestionRequest,
    InterviewDTO,
    ProfileQualityDTO,
    QuestionRunDTO,
    StartInterviewRequest,
    analytics_dto,
    interview_dto,
    question_dto,
)
from app.application.profile_analytics import build_analytics, filter_options
from app.application.research_access import ResearchAccess, topic_snapshot
from app.core.errors import AccessError, InterviewNotFoundError
from app.rules.profile_quality import assess_profile_quality

router = APIRouter(prefix="/interviews", tags=["interviews"])
ServicesDep = Annotated[Services, Depends(get_services)]


@router.post("", response_model=InterviewDTO, status_code=status.HTTP_201_CREATED)
async def start_interview(
    payload: StartInterviewRequest,
    services: ServicesDep,
    actor: ActorDep,
    accounts: AccountsDep,
) -> InterviewDTO:
    if payload.task_dir is not None:
        raise AccessError(403, "Материалы исследования настраивает администратор.")
    topic_id = payload.topic_id
    topics = accounts.workspace(actor)["topics"]
    if topic_id is None and len(topics) == 1:
        topic_id = topics[0]["id"]
    if topic_id is None:
        raise AccessError(422, "Выберите тему.")
    topic = accounts.topic(actor, topic_id)
    interview = await services.start_interview.execute(
        payload.respondent_count,
        created_by=actor.id,
        scope=topic_snapshot(topic),
        seed=payload.seed,
        task_dir=payload.task_dir,
        title=payload.title,
        objective=payload.objective,
        audience=payload.audience,
    )
    return interview_dto(interview)


@router.get("", response_model=list[InterviewDTO])
async def list_interviews(
    services: ServicesDep,
    actor: ActorDep,
    accounts: AccountsDep,
) -> list[InterviewDTO]:
    return [
        interview_dto(interview)
        for interview in await ResearchAccess(accounts, services.storage).list(actor)
    ]


@router.get("/{interview_id}", response_model=InterviewDTO)
async def get_interview(
    interview_id: str, services: ServicesDep, actor: ActorDep, accounts: AccountsDep
) -> InterviewDTO:
    interview = await ResearchAccess(accounts, services.storage).load(
        actor, interview_id
    )
    return interview_dto(interview)


@router.post("/{interview_id}/questions", response_model=QuestionRunDTO)
async def ask_question(
    interview_id: str,
    payload: AskQuestionRequest,
    services: ServicesDep,
    actor: ActorDep,
    accounts: AccountsDep,
) -> QuestionRunDTO:
    from app.core.config import get_settings

    access = ResearchAccess(accounts, services.storage)
    interview = await access.load(actor, interview_id)
    if interview.status != "active":
        raise AccessError(409, "Интервью завершено.")
    question = payload.question.strip()
    if len(question) < 2:
        raise AccessError(422, "Введите вопрос.")
    timeout = get_settings().question_timeout
    with access.question_lease(actor, interview, timeout):
        try:
            async with asyncio.timeout(timeout):
                interview = await access.load(actor, interview_id)
                if interview.status != "active":
                    raise AccessError(409, "Интервью завершено.")
                check = await services.topic_guard.check(interview, question)
                result = await services.ask_question.execute(
                    interview_id,
                    question,
                    created_by=actor.id,
                    author_name=actor.username,
                    topic_check=check,
                    before_save=lambda: access.check_owner(actor, interview_id),
                )
        except TimeoutError as exc:
            raise AccessError(
                504, "Опрос превысил время ожидания. Попробуйте меньший пул."
            ) from exc
        except AccessError as exc:
            with accounts.db.connect() as db:
                accounts.audit(
                    db,
                    actor.id,
                    interview.company_id,
                    "question_rejected",
                    {"status": exc.status},
                )
            raise
    with accounts.db.connect() as db:
        accounts.audit(
            db,
            actor.id,
            interview.company_id,
            "question_completed",
            {"question_id": result.id},
        )
    return question_dto(result)


@router.get("/{interview_id}/profile-quality", response_model=ProfileQualityDTO)
async def get_profile_quality(
    interview_id: str, services: ServicesDep, actor: ActorDep, accounts: AccountsDep
) -> ProfileQualityDTO:
    interview = await ResearchAccess(accounts, services.storage).load(
        actor, interview_id
    )
    return ProfileQualityDTO(
        **assess_profile_quality(
            [item.profile for item in interview.respondents],
            unverified_profiles=(
                item.profile
                for item in interview.respondents
                if item.biography_id is None
            ),
        )
    )


@router.post(
    "/{interview_id}/questions/{question_id}/analytics", response_model=AnalyticsDTO
)
async def get_question_analytics(
    interview_id: str,
    question_id: str,
    payload: AnalyticsRequest,
    services: ServicesDep,
    actor: ActorDep,
    accounts: AccountsDep,
) -> AnalyticsDTO:
    interview = await ResearchAccess(accounts, services.storage).load(
        actor, interview_id
    )
    run = next((item for item in interview.questions if item.id == question_id), None)
    if run is None:
        raise InterviewNotFoundError(f"Question run {question_id} was not found")
    result = build_analytics(
        interview.respondents,
        run.answers,
        filters=payload.filters,
        cross_tab_field=payload.cross_tab_field,
        compare_field=payload.compare_field,
    )
    return analytics_dto(result, filter_options(interview.respondents))


@router.post("/{interview_id}/close", response_model=InterviewDTO)
async def close_interview(
    interview_id: str, services: ServicesDep, actor: ActorDep, accounts: AccountsDep
) -> InterviewDTO:
    interview = await ResearchAccess(accounts, services.storage).load(
        actor, interview_id
    )
    access = ResearchAccess(accounts, services.storage)
    with access.question_lease(actor, interview, 30):
        interview = await access.load(actor, interview_id)
        interview.close()
        await services.storage.save(interview)
    return interview_dto(interview)


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview(
    interview_id: str, services: ServicesDep, actor: ActorDep, accounts: AccountsDep
) -> Response:
    interview = await ResearchAccess(accounts, services.storage).load(
        actor, interview_id
    )
    access = ResearchAccess(accounts, services.storage)
    with access.question_lease(actor, interview, 30):
        await access.load(actor, interview_id)
        await services.storage.delete(interview_id)
    with accounts.db.connect() as db:
        accounts.audit(
            db,
            actor.id,
            interview.company_id,
            "interview_deleted",
            {"id": interview_id},
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
