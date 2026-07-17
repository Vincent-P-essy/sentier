"""Optional LLM question generation (Anthropic API).

Sentier is offline-first: the bank in the content pack always works. This
module adds variety on demand — `sentier quiz --fresh` synthesises a new
question for the current concept, validated through the same Question model
as authored content, and falls back to the bank on any failure.

The completion function is injectable, so everything here is testable without
a network or a key.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime, timezone

from pydantic import ValidationError

from sentier.content import Concept, Question, validate_question
from sentier.errors import ContentError, GenerationError

UTC = timezone.utc

DEFAULT_MODEL = "claude-opus-4-8"

_SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["mcq"]},
        "prompt": {"type": "string"},
        "choices": {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "c": {"type": "string"},
                "d": {"type": "string"},
            },
            "required": ["a", "b", "c", "d"],
            "additionalProperties": False,
        },
        "answer": {"type": "string", "enum": ["a", "b", "c", "d"]},
        "explanation": {"type": "string"},
    },
    "required": ["kind", "prompt", "choices", "answer", "explanation"],
    "additionalProperties": False,
}


def build_prompt(concept: Concept) -> str:
    example = concept.questions[0].prompt if concept.questions else "(none)"
    return (
        "Write one new multiple-choice question testing practical understanding "
        f"of the concept below. Do not paraphrase the existing example.\n\n"
        f"Concept: {concept.title}\n"
        f"Summary: {concept.summary.strip()}\n"
        f"Existing example (do not reuse): {example}\n\n"
        "Difficulty: someone who just studied the summary should get it right "
        "only if they actually understood it. Exactly one correct choice; "
        "distractors must be plausible mistakes. Keep the prompt under 60 words."
    )


def generate_question(
    concept: Concept,
    complete: Callable[[str], str] | None = None,
    model: str = DEFAULT_MODEL,
) -> Question:
    """Generate a fresh MCQ for `concept`; raises GenerationError on failure."""
    completion = complete or (lambda prompt: _anthropic_complete(prompt, model))
    raw = completion(build_prompt(concept))
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise GenerationError(f"model returned invalid JSON: {exc}") from exc
    payload["id"] = f"{concept.id}-gen-{datetime.now(UTC):%Y%m%d%H%M%S}"
    try:
        question = Question.model_validate(payload)
        validate_question(concept.id, question)
    except ValidationError as exc:
        raise GenerationError(f"generated question is malformed: {exc.errors()[0]['msg']}") from exc
    except ContentError as exc:
        raise GenerationError(f"generated question is malformed: {exc}") from exc
    return question


def _anthropic_complete(prompt: str, model: str) -> str:  # pragma: no cover - network
    try:
        import anthropic
    except ImportError as exc:
        raise GenerationError("the anthropic package is not installed") from exc
    try:
        client = anthropic.Anthropic()
        with client.messages.stream(
            model=model,
            max_tokens=2_000,
            output_config={"format": {"type": "json_schema", "schema": _SCHEMA}},
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            message = stream.get_final_message()
    except Exception as exc:
        raise GenerationError(
            f"question generation failed: {exc}\nSet ANTHROPIC_API_KEY, or drop --fresh."
        ) from exc
    parts = [block.text for block in message.content if getattr(block, "type", "") == "text"]
    return "".join(parts)
