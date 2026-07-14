from __future__ import annotations

from pathlib import Path

import pytest

from conftest import concept_dict, write_pack
from sentier.content import ContentPack
from sentier.errors import ContentError


def test_builtin_pack_loads(pack: ContentPack) -> None:
    assert pack.manifest.name == "python-foundations"
    assert len(pack.concepts) == 14
    assert sum(len(c.questions) for c in pack.concepts.values()) == 30
    assert pack.concepts["dfs"].prerequisites == ["graphs-repr", "recursion"]


def test_closure_is_transitive(pack: ContentPack) -> None:
    closure = pack.closure("dfs")
    assert closure == {
        "dfs",
        "graphs-repr",
        "recursion",
        "dicts",
        "lists",
        "functions",
        "control-flow",
        "variables",
    }


def test_topo_order_is_deterministic_and_prereq_first(pack: ContentPack) -> None:
    closure = pack.closure("dfs")
    order = pack.topo_order(closure)
    assert order == [
        "variables",
        "control-flow",
        "functions",
        "lists",
        "dicts",
        "graphs-repr",
        "recursion",
        "dfs",
    ]
    assert order == pack.topo_order(closure)  # stable


def test_dependents_in(pack: ContentPack) -> None:
    closure = pack.closure("graph-algorithms")
    assert pack.dependents_in("recursion", closure) == ["dfs"]
    assert pack.dependents_in("graphs-repr", closure) == ["bfs", "dfs"]


def test_unknown_concept_lists_available(pack: ContentPack) -> None:
    with pytest.raises(ContentError, match="available"):
        pack.concept("quantum-computing")


def test_dangling_prerequisite(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [concept_dict("a", prerequisites=("ghost",))])
    with pytest.raises(ContentError, match="unknown concept 'ghost'"):
        ContentPack.load(directory)


def test_cycle_detection(tmp_path: Path) -> None:
    directory = write_pack(
        tmp_path / "p",
        [concept_dict("a", prerequisites=("b",)), concept_dict("b", prerequisites=("a",))],
    )
    with pytest.raises(ContentError, match="cycle"):
        ContentPack.load(directory)


def test_duplicate_concept_id(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [concept_dict("a")])
    duplicate = concept_dict("a")
    import yaml

    (directory / "other.yaml").write_text(yaml.safe_dump(duplicate), encoding="utf-8")
    with pytest.raises(ContentError, match="duplicate concept id"):
        ContentPack.load(directory)


def test_duplicate_question_id(tmp_path: Path) -> None:
    shared = {
        "id": "same-q",
        "kind": "mcq",
        "prompt": "?",
        "choices": {"a": "1", "b": "2"},
        "answer": "a",
    }
    directory = write_pack(
        tmp_path / "p",
        [
            concept_dict("a", questions=[dict(shared)]),
            concept_dict("b", questions=[dict(shared)]),
        ],
    )
    with pytest.raises(ContentError, match="duplicate question id"):
        ContentPack.load(directory)


def test_mcq_answer_must_be_a_choice(tmp_path: Path) -> None:
    bad = concept_dict(
        "a",
        questions=[
            {
                "id": "a-q1",
                "kind": "mcq",
                "prompt": "?",
                "choices": {"a": "1", "b": "2"},
                "answer": "z",
            }
        ],
    )
    with pytest.raises(ContentError, match="not a choice key"):
        ContentPack.load(write_pack(tmp_path / "p", [bad]))


def test_mcq_needs_two_choices(tmp_path: Path) -> None:
    bad = concept_dict(
        "a",
        questions=[
            {"id": "a-q1", "kind": "mcq", "prompt": "?", "choices": {"a": "1"}, "answer": "a"}
        ],
    )
    with pytest.raises(ContentError, match="two choices"):
        ContentPack.load(write_pack(tmp_path / "p", [bad]))


def test_short_needs_accept_list(tmp_path: Path) -> None:
    bad = concept_dict(
        "a", questions=[{"id": "a-q1", "kind": "short", "prompt": "?", "accept": []}]
    )
    with pytest.raises(ContentError, match="accept"):
        ContentPack.load(write_pack(tmp_path / "p", [bad]))


def test_missing_manifest(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(ContentError, match=r"pack\.yaml"):
        ContentPack.load(tmp_path / "empty")


def test_pack_without_concepts(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [])
    with pytest.raises(ContentError, match="no concepts"):
        ContentPack.load(directory)


def test_broken_yaml(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [concept_dict("a")])
    (directory / "broken.yaml").write_text("id: [unclosed", encoding="utf-8")
    with pytest.raises(ContentError, match=r"broken\.yaml"):
        ContentPack.load(directory)


def test_validation_error_names_the_file(tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [concept_dict("a")])
    (directory / "bad.yaml").write_text("id: b\ntitle: B\n", encoding="utf-8")  # no summary
    with pytest.raises(ContentError, match=r"bad\.yaml"):
        ContentPack.load(directory)
