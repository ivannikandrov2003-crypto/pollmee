from dataclasses import dataclass
from functools import lru_cache

from app.application.analyze_answers import AnalyzeAnswers
from app.application.answer_generator import AnswerGenerator
from app.application.ask_question import AskQuestion
from app.application.categorize_answers import CategorizeAnswers
from app.application.generate_respondents import GenerateRespondents
from app.application.start_interview import StartInterview
from app.core.config import Settings, get_settings
from app.integrations.llm.factory import create_chat_model
from app.integrations.storage.base import InterviewStorage
from app.integrations.storage.sqlite import SQLiteInterviewStorage


@dataclass(slots=True)
class Services:
    storage: InterviewStorage
    start_interview: StartInterview
    ask_question: AskQuestion


@lru_cache
def get_services() -> Services:
    settings: Settings = get_settings()
    storage = SQLiteInterviewStorage(settings.database_path)
    model = create_chat_model(settings)
    answer_generator = AnswerGenerator(model)
    categorizer = CategorizeAnswers(model)
    analyzer = AnalyzeAnswers(model)
    return Services(
        storage=storage,
        start_interview=StartInterview(
            storage, GenerateRespondents(settings), settings
        ),
        ask_question=AskQuestion(
            storage,
            answer_generator,
            categorizer,
            analyzer,
            concurrency=settings.answer_concurrency,
            skill_path=settings.skill_path,
        ),
    )
