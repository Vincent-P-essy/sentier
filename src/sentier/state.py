"""Learner state in SQLite: mastery per concept, an append-only event log.

The event log is the source of truth for *how* a learner got where they are
(every attempt, every score), while the mastery table is the fast current
view. One file can hold any number of learners.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Any

from sentier import mastery as mastery_model
from sentier.errors import StateError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS mastery (
    learner TEXT NOT NULL,
    concept TEXT NOT NULL,
    score REAL NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    correct INTEGER NOT NULL DEFAULT 0,
    introduced INTEGER NOT NULL DEFAULT 0,
    last_attempt TEXT,
    due TEXT,
    PRIMARY KEY (learner, concept)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    learner TEXT NOT NULL,
    concept TEXT NOT NULL,
    question TEXT NOT NULL,
    correct INTEGER NOT NULL,
    score_after REAL NOT NULL
);
"""


class LearnerStore:
    def __init__(self, path: Path, learner: str = "default") -> None:
        self.learner = learner
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._con = sqlite3.connect(str(path))
            self._con.executescript(_SCHEMA)
        except sqlite3.Error as exc:
            raise StateError(f"could not open learner state at {path}: {exc}") from exc

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> LearnerStore:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    # -- reads ------------------------------------------------------------------

    def _row(self, concept: str) -> tuple[Any, ...] | None:
        cursor = self._con.execute(
            "SELECT score, attempts, correct, introduced, due FROM mastery "
            "WHERE learner = ? AND concept = ?",
            (self.learner, concept),
        )
        row: tuple[Any, ...] | None = cursor.fetchone()
        return row

    def mastery(self, concept: str) -> float:
        row = self._row(concept)
        return float(row[0]) if row else 0.0

    def attempts(self, concept: str) -> int:
        row = self._row(concept)
        return int(row[1]) if row else 0

    def is_introduced(self, concept: str) -> bool:
        row = self._row(concept)
        return bool(row[3]) if row else False

    def due_reviews(self, now: datetime) -> list[tuple[str, float]]:
        """Concepts whose scheduled review has passed, most overdue first."""
        cursor = self._con.execute(
            "SELECT concept, score FROM mastery "
            "WHERE learner = ? AND attempts > 0 AND due IS NOT NULL AND due <= ? "
            "ORDER BY due ASC",
            (self.learner, now.isoformat()),
        )
        return [(str(concept), float(score)) for concept, score in cursor.fetchall()]

    def question_history(self, concept: str) -> dict[str, str]:
        """Last time each question of this concept was asked (question id -> ts)."""
        cursor = self._con.execute(
            "SELECT question, MAX(ts) FROM events "
            "WHERE learner = ? AND concept = ? GROUP BY question",
            (self.learner, concept),
        )
        return {str(question): str(ts) for question, ts in cursor.fetchall()}

    def snapshot(self) -> list[dict[str, Any]]:
        cursor = self._con.execute(
            "SELECT concept, score, attempts, correct, due FROM mastery "
            "WHERE learner = ? AND attempts > 0 ORDER BY score DESC, concept",
            (self.learner,),
        )
        return [
            {
                "concept": str(concept),
                "score": float(score),
                "attempts": int(attempts),
                "correct": int(correct),
                "due": due,
            }
            for concept, score, attempts, correct, due in cursor.fetchall()
        ]

    # -- writes ------------------------------------------------------------------

    def mark_introduced(self, concept: str, now: datetime) -> None:
        self._con.execute(
            "INSERT INTO mastery (learner, concept, introduced, last_attempt) "
            "VALUES (?, ?, 1, ?) "
            "ON CONFLICT (learner, concept) DO UPDATE SET introduced = 1",
            (self.learner, concept, now.isoformat()),
        )
        self._con.commit()

    def record(self, concept: str, question_id: str, correct: bool, now: datetime) -> float:
        """Apply one answer: update mastery, schedule the review, log the event."""
        before = self.mastery(concept)
        after = mastery_model.update(before, correct)
        due = mastery_model.next_due(now, after)
        self._con.execute(
            "INSERT INTO mastery (learner, concept, score, attempts, correct, introduced,"
            " last_attempt, due) VALUES (?, ?, ?, 1, ?, 1, ?, ?) "
            "ON CONFLICT (learner, concept) DO UPDATE SET "
            "score = ?, attempts = mastery.attempts + 1, "
            "correct = mastery.correct + ?, last_attempt = ?, due = ?",
            (
                self.learner,
                concept,
                after,
                1 if correct else 0,
                now.isoformat(),
                due.isoformat(),
                after,
                1 if correct else 0,
                now.isoformat(),
                due.isoformat(),
            ),
        )
        self._con.execute(
            "INSERT INTO events (ts, learner, concept, question, correct, score_after) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (now.isoformat(), self.learner, concept, question_id, 1 if correct else 0, after),
        )
        self._con.commit()
        return after

    def seed(self, scores: dict[str, float], now: datetime) -> None:
        """Set initial mastery directly (placement results, tests, demos)."""
        for concept, score in scores.items():
            due = mastery_model.next_due(now, score)
            self._con.execute(
                "INSERT INTO mastery (learner, concept, score, attempts, correct,"
                " introduced, last_attempt, due) VALUES (?, ?, ?, 1, 1, 1, ?, ?) "
                "ON CONFLICT (learner, concept) DO UPDATE SET score = ?, due = ?",
                (
                    self.learner,
                    concept,
                    score,
                    now.isoformat(),
                    due.isoformat(),
                    score,
                    due.isoformat(),
                ),
            )
        self._con.commit()
