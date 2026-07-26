import copy
from random import Random

from app.core.config import Settings
from app.domain.respondent import Respondent
from app.domain.task import TaskData
from app.integrations.docs.task_loader import (
    apply_task_overlays,
    load_respondents,
)
from app.rules.causal_validation import validate_profile
from app.rules.profile_generation import generate_profiles


class GenerateRespondents:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def execute(
        self,
        count: int,
        *,
        seed: int | None,
        task_data: TaskData,
    ) -> list[Respondent]:
        source = task_data.respondents_path
        if source is None and self.settings.respondents_path.is_file():
            source = self.settings.respondents_path
        if source:
            profiles = load_respondents(source)
            if len(profiles) < count:
                raise ValueError(
                    f"Requested {count} respondents, but {source} contains "
                    f"{len(profiles)}"
                )
            profiles = copy.deepcopy(profiles)
            Random(seed).shuffle(profiles)
            profiles = profiles[:count]
        else:
            profiles = generate_profiles(count, seed=seed)
        profiles = apply_task_overlays(profiles, task_data)
        respondents: list[Respondent] = []
        for index, profile in enumerate(profiles, start=1):
            respondent_id = str(
                profile.get("respondent_id") or f"respondent_{index:03d}"
            )
            profile["respondent_id"] = respondent_id
            warnings = validate_profile(profile)
            if warnings:
                profile["causal_conflict_warnings"] = [
                    {
                        "code": warning.code,
                        "message": warning.message,
                        "risk_level": warning.risk_level,
                    }
                    for warning in warnings
                ]
            respondents.append(Respondent(respondent_id, profile))
        return respondents
