"""The mastery model: one number per (learner, concept), explainable on purpose.

Mastery is an exponentially weighted moving average pulled toward 1 on a
correct answer and toward 0 on a miss — recent evidence dominates, old
evidence decays, and the math fits in one line a teacher could check.
Review scheduling grows quadratically with mastery: shaky concepts come back
tomorrow, solid ones in two weeks.
"""

from __future__ import annotations

from datetime import datetime, timedelta

#: Learning rate of the EWMA update.
ALPHA = 0.35
#: A concept at or above this mastery is considered learned.
THRESHOLD = 0.8
#: Review interval bounds (days): 1 + score^2 * (MAX_DAYS - 1).
_MAX_DAYS = 14.0


def update(score: float, correct: bool) -> float:
    """Pull the score toward 1.0 (correct) or 0.0 (miss)."""
    target = 1.0 if correct else 0.0
    moved = score + ALPHA * (target - score)
    return round(min(1.0, max(0.0, moved)), 4)


def review_interval(score: float) -> timedelta:
    """1 day for a shaky concept, up to 14 for a solid one."""
    days = 1.0 + (score * score) * (_MAX_DAYS - 1.0)
    return timedelta(days=days)


def next_due(now: datetime, score: float) -> datetime:
    return now + review_interval(score)
