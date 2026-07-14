from __future__ import annotations

from datetime import timedelta

import pytest

from conftest import NOW
from sentier.content import ContentPack, Question
from sentier.errors import ContentError
from sentier.quiz import correct_answer, grade, select_question
from sentier.state import LearnerStore


def test_selection_prefers_never_asked(pack: ContentPack, store: LearnerStore) -> None:
    concept = pack.concept("variables")
    first = select_question(concept, store)
    assert first.id == "variables-alias"  # id order among never-asked
    store.record("variables", first.id, correct=True, now=NOW)
    assert select_question(concept, store).id == "variables-rebind"


def test_selection_rotates_least_recently_asked(pack: ContentPack, store: LearnerStore) -> None:
    concept = pack.concept("variables")
    store.record("variables", "variables-alias", correct=True, now=NOW)
    store.record("variables", "variables-rebind", correct=True, now=NOW + timedelta(minutes=1))
    assert select_question(concept, store).id == "variables-alias"


def test_concept_without_questions(store: LearnerStore) -> None:
    concept_data = {"id": "empty", "title": "E", "summary": "s"}
    from sentier.content import Concept

    with pytest.raises(ContentError, match="no questions"):
        select_question(Concept.model_validate(concept_data), store)


def _mcq() -> Question:
    return Question.model_validate(
        {
            "id": "q",
            "kind": "mcq",
            "prompt": "?",
            "choices": {"a": "a stack", "b": "a queue"},
            "answer": "b",
        }
    )


def _short() -> Question:
    return Question.model_validate(
        {"id": "q", "kind": "short", "prompt": "?", "accept": ["stack", "a stack"]}
    )


def test_mcq_grading_accepts_key_and_text() -> None:
    question = _mcq()
    assert grade(question, "b")
    assert grade(question, " B ")
    assert grade(question, "a queue")
    assert not grade(question, "a")
    assert not grade(question, "")


def test_short_grading_normalises() -> None:
    question = _short()
    assert grade(question, "  Stack ")
    assert grade(question, "A   STACK")
    assert not grade(question, "queue")


def test_correct_answer_rendering() -> None:
    assert correct_answer(_mcq()) == "b) a queue"
    assert correct_answer(_short()) == "stack"
