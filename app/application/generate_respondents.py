import json
from functools import lru_cache
from pathlib import Path
from random import Random
from threading import Lock

from app.core.config import Settings
from app.core.errors import InsufficientBiographiesError
from app.domain.respondent import Respondent, RespondentBiography
from app.domain.task import TaskData
from app.integrations.docs.task_loader import apply_task_overlays, parse_respondents
from app.rules.causal_validation import validate_profile
from app.rules.profile_generation import generate_profiles
from app.rules.profile_quality import missing_profile_fields


def _build_catalog(
    source: Path | None, contents: bytes, overlays: str
) -> tuple[RespondentBiography, ...]:
    if source is None:
        # Keep the catalog larger than the largest supported interview.
        profiles = generate_profiles(1000, seed=0) + generate_profiles(1000, seed=1)
        for index, profile in enumerate(profiles, start=1):
            profile["respondent_id"] = f"biography_{index:04d}"
    else:
        profiles = parse_respondents(contents, source)
        for index, profile in enumerate(profiles, start=1):
            profile["respondent_id"] = str(
                profile.get("respondent_id") or f"biography_{index:04d}"
            )

    ids = [profile["respondent_id"] for profile in profiles]
    if len(set(ids)) != len(ids):
        raise ValueError("Respondent biography IDs must be unique")
    global_overlay, records, by_id = json.loads(overlays)
    prepared = apply_task_overlays(
        profiles,
        TaskData(
            profile_overlay=global_overlay,
            record_overlays=tuple(records),
            biography_overlays=by_id,
        ),
    )
    catalog: list[RespondentBiography] = []
    for biography_id, profile in zip(ids, prepared, strict=True):
        profile.pop("respondent_id", None)
        profile.pop("causal_conflict_warnings", None)
        if not missing_profile_fields(profile) and not validate_profile(profile):
            catalog.append(RespondentBiography(biography_id, profile))
    return tuple(catalog)


class GenerateRespondents:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._catalog = lru_cache(maxsize=4)(_build_catalog)
        self._catalog_lock = Lock()

    def execute(
        self,
        count: int,
        *,
        seed: int | None,
        task_data: TaskData,
    ) -> list[Respondent]:
        if not 1 <= count <= 1000:
            raise ValueError("respondent_count must be between 1 and 1000")
        source = task_data.respondents_path
        if source is None and self.settings.respondents_path.is_file():
            source = self.settings.respondents_path
        contents = source.read_bytes() if source is not None else b""
        overlays = json.dumps(
            (
                task_data.profile_overlay,
                task_data.record_overlays,
                task_data.biography_overlays,
            ),
            sort_keys=True,
        )
        with self._catalog_lock:
            catalog = self._catalog(source, contents, overlays)
        if len(catalog) < count:
            raise InsufficientBiographiesError(
                f"Запрошено респондентов: {count}. "
                f"Доступно проверенных биографий: {len(catalog)}."
            )
        selection = Random(seed).sample(catalog, count)
        return [
            biography.instantiate(f"respondent_{index:03d}")
            for index, biography in enumerate(selection, start=1)
        ]
