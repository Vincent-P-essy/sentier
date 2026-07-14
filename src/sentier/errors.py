"""Exception hierarchy. Everything user-facing derives from SentierError."""

from __future__ import annotations


class SentierError(Exception):
    """Base class for failures that should surface as a clean CLI error."""


class ContentError(SentierError):
    """A content pack is malformed: bad YAML, dangling prerequisite, cycle."""


class StateError(SentierError):
    """The learner state store rejected an operation."""


class GenerationError(SentierError):
    """LLM question generation failed or is unavailable."""
