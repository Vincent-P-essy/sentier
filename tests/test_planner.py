from __future__ import annotations

import pytest

from conftest import NOW
from sentier.content import ContentPack
from sentier.errors import ContentError
from sentier.planner import build_plan
from sentier.state import LearnerStore


def test_fresh_learner_gets_the_full_trail(pack: ContentPack, store: LearnerStore) -> None:
    steps = build_plan(pack, store, "graph-algorithms")
    assert [step.concept_id for step in steps] == [
        "variables",
        "control-flow",
        "functions",
        "lists",
        "dicts",
        "graphs-repr",
        "bfs",
        "recursion",
        "dfs",
        "graph-algorithms",
    ]
    assert steps[0].reason == "prerequisite of control-flow"
    assert steps[-1].reason == "the goal"


def test_mastered_concepts_leave_the_trail(pack: ContentPack, store: LearnerStore) -> None:
    store.seed({"variables": 0.95, "control-flow": 0.9, "lists": 0.85}, NOW)
    steps = build_plan(pack, store, "dfs")
    ids = [step.concept_id for step in steps]
    assert "variables" not in ids
    assert ids[0] == "functions"


def test_the_flagship_scenario(pack: ContentPack, store: LearnerStore) -> None:
    """Learner wants graphs, masters everything except recursion:
    the trail re-routes through recursion before DFS."""
    mastered = pack.closure("graph-algorithms") - {"recursion", "dfs", "graph-algorithms"}
    store.seed(dict.fromkeys(mastered, 0.9), NOW)
    store.seed({"recursion": 0.3}, NOW)

    steps = build_plan(pack, store, "graph-algorithms")
    assert [step.concept_id for step in steps] == ["recursion", "dfs", "graph-algorithms"]
    assert steps[0].reason == "prerequisite of dfs"


def test_empty_plan_when_everything_is_mastered(pack: ContentPack, store: LearnerStore) -> None:
    store.seed(dict.fromkeys(pack.closure("dfs"), 0.9), NOW)
    assert build_plan(pack, store, "dfs") == []


def test_unknown_goal(pack: ContentPack, store: LearnerStore) -> None:
    with pytest.raises(ContentError, match="unknown concept"):
        build_plan(pack, store, "category-theory")
