from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from conftest import NOW
from sentier.state import LearnerStore


def test_unknown_concept_defaults(store: LearnerStore) -> None:
    assert store.mastery("dfs") == 0.0
    assert store.attempts("dfs") == 0
    assert not store.is_introduced("dfs")


def test_record_updates_mastery_and_counts(store: LearnerStore) -> None:
    after = store.record("dfs", "dfs-q1", correct=True, now=NOW)
    assert after == 0.35
    assert store.mastery("dfs") == 0.35
    assert store.attempts("dfs") == 1
    after = store.record("dfs", "dfs-q2", correct=False, now=NOW)
    assert after == 0.2275
    assert store.attempts("dfs") == 2


def test_question_history_tracks_last_ask(store: LearnerStore) -> None:
    store.record("dfs", "dfs-q1", correct=True, now=NOW)
    store.record("dfs", "dfs-q1", correct=True, now=NOW + timedelta(minutes=5))
    store.record("dfs", "dfs-q2", correct=True, now=NOW + timedelta(minutes=2))
    history = store.question_history("dfs")
    assert set(history) == {"dfs-q1", "dfs-q2"}
    assert history["dfs-q1"] > history["dfs-q2"]


def test_due_reviews_after_the_interval(store: LearnerStore) -> None:
    store.record("dfs", "dfs-q1", correct=True, now=NOW)
    assert store.due_reviews(NOW) == []
    later = NOW + timedelta(days=30)
    assert [concept for concept, _ in store.due_reviews(later)] == ["dfs"]


def test_learners_are_isolated(tmp_path: Path) -> None:
    path = tmp_path / "shared.sqlite3"
    with LearnerStore(path, "alice") as alice:
        alice.record("dfs", "dfs-q1", correct=True, now=NOW)
    with LearnerStore(path, "bob") as bob:
        assert bob.mastery("dfs") == 0.0
    with LearnerStore(path, "alice") as alice:
        assert alice.mastery("dfs") == 0.35  # and it persisted across reopen


def test_mark_introduced(store: LearnerStore) -> None:
    store.mark_introduced("dfs", NOW)
    assert store.is_introduced("dfs")
    assert store.attempts("dfs") == 0  # introducing is not attempting


def test_seed_sets_scores_directly(store: LearnerStore) -> None:
    store.seed({"variables": 0.9, "recursion": 0.3}, NOW)
    assert store.mastery("variables") == 0.9
    assert store.mastery("recursion") == 0.3
    assert store.is_introduced("variables")


def test_snapshot_orders_by_score(store: LearnerStore) -> None:
    store.record("dfs", "dfs-q1", correct=False, now=NOW)
    store.record("bfs", "bfs-q1", correct=True, now=NOW)
    snapshot = store.snapshot()
    assert [row["concept"] for row in snapshot] == ["bfs", "dfs"]
    assert snapshot[0]["attempts"] == 1
