from __future__ import annotations

from datetime import timedelta

import pytest

from conftest import NOW
from sentier import mastery


def test_update_moves_toward_one_on_correct() -> None:
    assert mastery.update(0.0, correct=True) == pytest.approx(0.35)
    assert mastery.update(0.35, correct=True) == pytest.approx(0.5775)


def test_update_moves_toward_zero_on_miss() -> None:
    assert mastery.update(1.0, correct=False) == pytest.approx(0.65)
    assert mastery.update(0.0, correct=False) == 0.0


def test_four_correct_answers_reach_mastery() -> None:
    score = 0.0
    for _ in range(4):
        score = mastery.update(score, correct=True)
    assert score >= mastery.THRESHOLD


def test_scores_stay_in_bounds() -> None:
    assert 0.0 <= mastery.update(0.99, correct=True) <= 1.0
    assert 0.0 <= mastery.update(0.01, correct=False) <= 1.0


def test_review_interval_grows_with_mastery() -> None:
    assert mastery.review_interval(0.0) == timedelta(days=1)
    assert mastery.review_interval(1.0) == timedelta(days=14)
    assert mastery.review_interval(0.5) < mastery.review_interval(0.9)


def test_next_due_offsets_now() -> None:
    assert mastery.next_due(NOW, 0.0) == NOW + timedelta(days=1)
