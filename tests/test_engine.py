from __future__ import annotations

from datetime import timedelta

from conftest import NOW
from sentier.content import ContentPack
from sentier.engine import Engine
from sentier.mastery import THRESHOLD
from sentier.quiz import grade
from sentier.state import LearnerStore


def test_fresh_learner_studies_before_being_quizzed(pack: ContentPack, store: LearnerStore) -> None:
    engine = Engine(pack, store)
    first = engine.next_activity("dfs", NOW)
    assert first.kind == "study"
    assert first.concept is not None and first.concept.id == "variables"
    assert [step.concept_id for step in first.plan][:2] == ["variables", "control-flow"]

    second = engine.next_activity("dfs", NOW)
    assert second.kind == "quiz"
    assert second.concept is not None and second.concept.id == "variables"
    assert second.question is not None


def test_mastering_the_head_advances_the_trail(pack: ContentPack, store: LearnerStore) -> None:
    engine = Engine(pack, store)
    engine.next_activity("dfs", NOW)  # study variables
    for _ in range(4):  # four correct answers cross the threshold
        activity = engine.next_activity("dfs", NOW)
        assert activity.kind == "quiz" and activity.concept.id == "variables"
        engine.submit(activity.concept, activity.question, activity.question.answer, NOW)
    assert store.mastery("variables") >= THRESHOLD
    assert engine.next_activity("dfs", NOW).concept.id == "control-flow"


def test_failed_review_reroutes_the_trail(pack: ContentPack, store: LearnerStore) -> None:
    """The adaptive heart: a lapsed prerequisite pulls the trail back through it."""
    closure = pack.closure("graph-algorithms")
    seeded_long_ago = NOW - timedelta(days=20)
    store.seed(dict.fromkeys(closure - {"dfs", "graph-algorithms"}, 0.82), seeded_long_ago)

    engine = Engine(pack, store)
    activity = engine.next_activity("graph-algorithms", NOW)
    assert activity.kind == "review"  # overdue mastered concepts come first
    reviewed = activity.concept.id

    feedback = engine.submit(activity.concept, activity.question, "definitely wrong", NOW)
    assert not feedback.correct
    assert feedback.mastery_after < THRESHOLD

    # The lapsed concept is now back on the plan, ahead of everything it blocks.
    replanned = engine.next_activity("graph-algorithms", NOW)
    assert replanned.kind in {"quiz", "review"}
    plan_ids = [step.concept_id for step in replanned.plan]
    assert reviewed in plan_ids
    assert plan_ids.index(reviewed) < plan_ids.index("dfs")


def test_done_when_everything_is_mastered(pack: ContentPack, store: LearnerStore) -> None:
    store.seed(dict.fromkeys(pack.closure("dfs"), 0.95), NOW)
    assert Engine(pack, store).next_activity("dfs", NOW).kind == "done"


def test_simulated_learner_reaches_the_goal(pack: ContentPack, store: LearnerStore) -> None:
    """A learner weak at recursion still gets there — with extra recursion work."""
    engine = Engine(pack, store)
    recursion_misses = 2
    moment = NOW

    for _ in range(400):
        moment += timedelta(minutes=1)
        activity = engine.next_activity("graph-algorithms", moment)
        if activity.kind == "done":
            break
        if activity.kind == "study":
            continue
        question = activity.question
        assert question is not None
        if activity.concept.id == "recursion" and recursion_misses > 0:
            recursion_misses -= 1
            answer = "definitely wrong"
        else:
            answer = question.answer if question.kind == "mcq" else question.accept[0]
            assert grade(question, answer)
        engine.submit(activity.concept, question, answer, moment)
    else:
        raise AssertionError("the simulated learner never finished")

    for concept_id in pack.closure("graph-algorithms"):
        assert store.mastery(concept_id) >= THRESHOLD, concept_id
    # The weak concept demanded more attempts than an easy one.
    assert store.attempts("recursion") > store.attempts("variables")
