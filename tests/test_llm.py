from __future__ import annotations

import json

import pytest

from sentier.content import ContentPack
from sentier.errors import GenerationError
from sentier.llm import build_prompt, generate_question

_VALID = {
    "kind": "mcq",
    "prompt": "Which structure drives iterative DFS?",
    "choices": {"a": "a queue", "b": "a stack", "c": "a heap", "d": "a set"},
    "answer": "b",
    "explanation": "Last discovered, first explored.",
}


def test_prompt_carries_the_concept(pack: ContentPack) -> None:
    concept = pack.concept("dfs")
    prompt = build_prompt(concept)
    assert "Depth-first search" in prompt
    assert concept.questions[0].prompt in prompt
    assert "one correct choice" in prompt


def test_generation_with_injected_completion(pack: ContentPack) -> None:
    concept = pack.concept("dfs")
    question = generate_question(concept, complete=lambda prompt: json.dumps(_VALID))
    assert question.kind == "mcq"
    assert question.id.startswith("dfs-gen-")
    assert question.answer == "b"


def test_invalid_json_is_a_generation_error(pack: ContentPack) -> None:
    with pytest.raises(GenerationError, match="invalid JSON"):
        generate_question(pack.concept("dfs"), complete=lambda _: "not json at all")


def test_malformed_question_is_a_generation_error(pack: ContentPack) -> None:
    broken = dict(_VALID, answer="z")  # not a valid enum member
    with pytest.raises(GenerationError, match="malformed"):
        generate_question(pack.concept("dfs"), complete=lambda _: json.dumps(broken))
