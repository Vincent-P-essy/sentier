"""The session engine: what should this learner do right now?

Priorities, in order:
1. overdue reviews of concepts already learned (retention beats novelty),
2. the head of the current plan — introduced with its study material once,
   then quizzed until mastered,
3. done.

The plan is recomputed on every call, so mastery changes (including failures)
immediately re-route the trail.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from sentier.content import Concept, ContentPack, Question
from sentier.mastery import THRESHOLD
from sentier.planner import PlanStep, build_plan
from sentier.quiz import correct_answer, grade, select_question
from sentier.state import LearnerStore

ActivityKind = Literal["study", "quiz", "review", "done"]


@dataclass(slots=True)
class Activity:
    kind: ActivityKind
    concept: Concept | None = None
    question: Question | None = None
    plan: list[PlanStep] = field(default_factory=list)


@dataclass(slots=True)
class Feedback:
    correct: bool
    explanation: str
    expected: str
    mastery_before: float
    mastery_after: float
    mastered: bool


class Engine:
    def __init__(self, pack: ContentPack, store: LearnerStore) -> None:
        self.pack = pack
        self.store = store

    def next_activity(self, goal_id: str, now: datetime) -> Activity:
        plan = build_plan(self.pack, self.store, goal_id)
        planned = {step.concept_id for step in plan}

        # Reviews first — but only for learned concepts that are not already
        # back on the plan (a failed concept is re-learned, not re-reviewed).
        for concept_id, score in self.store.due_reviews(now):
            if score >= THRESHOLD and concept_id not in planned:
                concept = self.pack.concept(concept_id)
                return Activity(
                    kind="review",
                    concept=concept,
                    question=select_question(concept, self.store),
                    plan=plan,
                )

        if not plan:
            return Activity(kind="done", plan=[])

        head = self.pack.concept(plan[0].concept_id)
        if not self.store.is_introduced(head.id):
            self.store.mark_introduced(head.id, now)
            return Activity(kind="study", concept=head, plan=plan)
        return Activity(
            kind="quiz",
            concept=head,
            question=select_question(head, self.store),
            plan=plan,
        )

    def submit(self, concept: Concept, question: Question, answer: str, now: datetime) -> Feedback:
        before = self.store.mastery(concept.id)
        correct = grade(question, answer)
        after = self.store.record(concept.id, question.id, correct, now)
        return Feedback(
            correct=correct,
            explanation=question.explanation,
            expected=correct_answer(question),
            mastery_before=before,
            mastery_after=after,
            mastered=after >= THRESHOLD,
        )
