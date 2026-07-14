"""Content packs: a knowledge graph of concepts with embedded question banks.

A pack is a directory of YAML files — one concept per file plus a `pack.yaml`
manifest — validated hard at load time: unique ids, no dangling prerequisites,
no cycles, well-formed questions. The graph algorithms the whole engine relies
on (prerequisite closure, deterministic topological order) live here.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Literal, TypeVar

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator

from sentier.errors import ContentError

_ModelT = TypeVar("_ModelT", bound=BaseModel)

#: The built-in pack shipped with sentier.
BUILTIN_PACKS = Path(__file__).parent / "packs"


class Question(BaseModel):
    id: str
    kind: Literal["mcq", "short"]
    prompt: str
    choices: dict[str, str] = Field(default_factory=dict)
    answer: str = ""
    accept: list[str] = Field(default_factory=list)
    explanation: str = ""

    @field_validator("prompt")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value


class Concept(BaseModel):
    id: str
    title: str
    summary: str
    prerequisites: list[str] = Field(default_factory=list)
    resources: list[str] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)


class PackManifest(BaseModel):
    name: str
    version: str
    description: str = ""


class ContentPack:
    def __init__(self, manifest: PackManifest, concepts: dict[str, Concept]) -> None:
        self.manifest = manifest
        self.concepts = concepts
        self._validate()

    # -- loading ------------------------------------------------------------------

    @classmethod
    def load(cls, directory: Path) -> ContentPack:
        manifest_path = directory / "pack.yaml"
        if not manifest_path.is_file():
            raise ContentError(f"{directory} is not a content pack (no pack.yaml)")
        manifest = cls._parse(PackManifest, manifest_path)

        concepts: dict[str, Concept] = {}
        for path in sorted(directory.glob("*.yaml")):
            if path.name == "pack.yaml":
                continue
            concept = cls._parse(Concept, path)
            if concept.id in concepts:
                raise ContentError(f"duplicate concept id {concept.id!r} (in {path.name})")
            concepts[concept.id] = concept
        if not concepts:
            raise ContentError(f"{directory} contains no concepts")
        return cls(manifest, concepts)

    @staticmethod
    def _parse(model: type[_ModelT], path: Path) -> _ModelT:
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (yaml.YAMLError, OSError) as exc:
            raise ContentError(f"{path.name}: could not read: {exc}") from exc
        try:
            return model.model_validate(raw)
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(piece) for piece in first["loc"])
            raise ContentError(f"{path.name}: {location}: {first['msg']}") from exc

    # -- validation ---------------------------------------------------------------

    def _validate(self) -> None:
        question_ids: set[str] = set()
        for concept in self.concepts.values():
            for prerequisite in concept.prerequisites:
                if prerequisite not in self.concepts:
                    raise ContentError(
                        f"concept {concept.id!r} requires unknown concept {prerequisite!r}"
                    )
            for question in concept.questions:
                if question.id in question_ids:
                    raise ContentError(f"duplicate question id {question.id!r}")
                question_ids.add(question.id)
                validate_question(concept.id, question)
        self._reject_cycles()

    def _reject_cycles(self) -> None:
        indegree = {cid: len(c.prerequisites) for cid, c in self.concepts.items()}
        queue = deque(sorted(cid for cid, degree in indegree.items() if degree == 0))
        visited = 0
        while queue:
            current = queue.popleft()
            visited += 1
            for cid, concept in self.concepts.items():
                if current in concept.prerequisites:
                    indegree[cid] -= 1
                    if indegree[cid] == 0:
                        queue.append(cid)
        if visited != len(self.concepts):
            stuck = sorted(cid for cid, degree in indegree.items() if degree > 0)
            raise ContentError(f"prerequisite cycle involving: {', '.join(stuck)}")

    # -- graph queries --------------------------------------------------------------

    def concept(self, concept_id: str) -> Concept:
        try:
            return self.concepts[concept_id]
        except KeyError:
            raise ContentError(
                f"unknown concept {concept_id!r} (available: {', '.join(sorted(self.concepts))})"
            ) from None

    def closure(self, goal_id: str) -> set[str]:
        """The goal plus every transitive prerequisite."""
        self.concept(goal_id)
        seen: set[str] = set()
        stack = [goal_id]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(self.concepts[current].prerequisites)
        return seen

    def topo_order(self, subset: set[str]) -> list[str]:
        """Prerequisites-first order over `subset`, deterministic (id tie-break)."""
        indegree = {
            cid: sum(1 for p in self.concepts[cid].prerequisites if p in subset) for cid in subset
        }
        ready = sorted(cid for cid, degree in indegree.items() if degree == 0)
        order: list[str] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for cid in sorted(subset):
                if current in self.concepts[cid].prerequisites:
                    indegree[cid] -= 1
                    if indegree[cid] == 0:
                        ready.append(cid)
            ready.sort()
        return order

    def dependents_in(self, concept_id: str, subset: set[str]) -> list[str]:
        """Concepts in `subset` that directly require `concept_id`."""
        return sorted(cid for cid in subset if concept_id in self.concepts[cid].prerequisites)


def validate_question(concept_id: str, question: Question) -> None:
    """Semantic checks shared by authored and generated questions."""
    where = f"concept {concept_id!r}, question {question.id!r}"
    if question.kind == "mcq":
        if len(question.choices) < 2:
            raise ContentError(f"{where}: mcq needs at least two choices")
        if question.answer not in question.choices:
            raise ContentError(f"{where}: answer {question.answer!r} is not a choice key")
    elif not question.accept:
        raise ContentError(f"{where}: short answers need a non-empty `accept` list")
