"""The path planner: a goal becomes a prerequisite trail.

Take the goal's prerequisite closure, order it prerequisites-first
(deterministically), and keep only what the learner hasn't mastered yet. The
plan is recomputed from current mastery every time it's needed, so a failed
quiz that drops a prerequisite below threshold *automatically* re-routes the
trail through it — gap injection is emergent, not special-cased.
"""

from __future__ import annotations

from dataclasses import dataclass

from sentier.content import ContentPack
from sentier.mastery import THRESHOLD
from sentier.state import LearnerStore


@dataclass(slots=True)
class PlanStep:
    concept_id: str
    title: str
    reason: str
    mastery: float


def build_plan(pack: ContentPack, store: LearnerStore, goal_id: str) -> list[PlanStep]:
    """Unmastered concepts on the trail to `goal_id`, prerequisites first."""
    closure = pack.closure(goal_id)
    order = pack.topo_order(closure)
    steps: list[PlanStep] = []
    for concept_id in order:
        score = store.mastery(concept_id)
        if score >= THRESHOLD:
            continue
        concept = pack.concept(concept_id)
        steps.append(
            PlanStep(
                concept_id=concept_id,
                title=concept.title,
                reason=_reason(pack, concept_id, goal_id, closure),
                mastery=score,
            )
        )
    return steps


def _reason(pack: ContentPack, concept_id: str, goal_id: str, closure: set[str]) -> str:
    if concept_id == goal_id:
        return "the goal"
    dependents = pack.dependents_in(concept_id, closure)
    if dependents:
        return f"prerequisite of {dependents[0]}"
    return f"supports {goal_id}"
