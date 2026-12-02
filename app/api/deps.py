from dataclasses import dataclass
from functools import lru_cache

from app.application.analyze_answers import AnalyzeAnswers
from app.application.answer_generator import AnswerGenerator
from app.application.ask_question import AskQuestion
from app.application.categorize_answers import CategorizeAnswers
from app.application.generate_respondents import GenerateRespondents
from app.application.provenance import model_settings
from app.application.start_interview import StartInterview
from app.application.topic_guard import TopicGuard
from app.core.config import Settings, get_settings
from app.integrations.llm.factory import create_chat_model
from app.integrations.llm.tracing import TracedChatModel
from app.integrations.storage.base import InterviewStorage
from app.integrations.storage.sqlite import SQLiteInterviewStorage


@dataclass(slots=True)
class Services:
    storage: InterviewStorage
    start_interview: StartInterview
    ask_question: AskQuestion
    topic_guard: TopicGuard


@lru_cache
def get_services() -> Services:
    settings: Settings = get_settings()
    storage = SQLiteInterviewStorage(settings.database_path)
    model = create_chat_model(settings)
    if model is not None:
        model = TracedChatModel(model)
    answer_generator = AnswerGenerator(model)
    categorizer = CategorizeAnswers(model)
    analyzer = AnalyzeAnswers(model)
    return Services(
        topic_guard=TopicGuard(
            create_chat_model(settings.model_copy(update={"ollama_temperature": 0.0}))
        ),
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
            model_config=model_settings(settings),
        ),
    )
