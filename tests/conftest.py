"""Shared fixtures: the built-in pack, a temp store, synthetic pack builders."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
import yaml

from sentier.content import BUILTIN_PACKS, ContentPack
from sentier.state import LearnerStore

UTC = timezone.utc

NOW = datetime(2026, 7, 14, 12, 0, tzinfo=UTC)
BUILTIN = BUILTIN_PACKS / "python-foundations"


@pytest.fixture(scope="session")
def pack() -> ContentPack:
    return ContentPack.load(BUILTIN)


@pytest.fixture
def store(tmp_path: Path) -> Iterator[LearnerStore]:
    with LearnerStore(tmp_path / "state.sqlite3") as learner_store:
        yield learner_store


def concept_dict(
    concept_id: str,
    prerequisites: tuple[str, ...] = (),
    questions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if questions is None:
        questions = [
            {
                "id": f"{concept_id}-q1",
                "kind": "mcq",
                "prompt": f"What is {concept_id}?",
                "choices": {"a": "this", "b": "that"},
                "answer": "a",
                "explanation": "because",
            }
        ]
    return {
        "id": concept_id,
        "title": concept_id.title(),
        "summary": f"All about {concept_id}.",
        "prerequisites": list(prerequisites),
        "questions": questions,
    }


def write_pack(directory: Path, concepts: list[dict[str, Any]]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pack.yaml").write_text(
        yaml.safe_dump({"name": "tiny", "version": "1"}), encoding="utf-8"
    )
    for concept in concepts:
        (directory / f"{concept['id']}.yaml").write_text(yaml.safe_dump(concept), encoding="utf-8")
    return directory
