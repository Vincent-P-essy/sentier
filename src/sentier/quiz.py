"""Question selection and grading."""

from __future__ import annotations

import re

from sentier.content import Concept, Question
from sentier.errors import ContentError
from sentier.state import LearnerStore


def select_question(concept: Concept, store: LearnerStore) -> Question:
    """Least-recently-asked first; never-asked questions before all others."""
    if not concept.questions:
        raise ContentError(f"concept {concept.id!r} has no questions")
    history = store.question_history(concept.id)
    return min(
        concept.questions,
        key=lambda question: (history.get(question.id, ""), question.id),
    )


def grade(question: Question, answer: str) -> bool:
    given = _normalise(answer)
    if not given:
        return False
    if question.kind == "mcq":
        if given == _normalise(question.answer):
            return True
        # Accept the full text of the correct choice, not just its key.
        return given == _normalise(question.choices[question.answer])
    return given in {_normalise(accepted) for accepted in question.accept}


def correct_answer(question: Question) -> str:
    if question.kind == "mcq":
        return f"{question.answer}) {question.choices[question.answer]}"
    return question.accept[0]


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())
