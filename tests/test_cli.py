from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from conftest import BUILTIN, concept_dict, write_pack
from sentier.cli import main


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


def _state(tmp_path: Path) -> str:
    return str(tmp_path / "state.sqlite3")


def test_validate_builtin_pack(runner: CliRunner) -> None:
    result = runner.invoke(main, ["validate", str(BUILTIN)])
    assert result.exit_code == 0, result.output
    assert "14 concepts, 30 questions" in result.output
    assert "roots: variables" in result.output


def test_validate_rejects_broken_pack(runner: CliRunner, tmp_path: Path) -> None:
    directory = write_pack(tmp_path / "p", [concept_dict("a", prerequisites=("ghost",))])
    result = runner.invoke(main, ["validate", str(directory)])
    assert result.exit_code == 1
    assert "ghost" in result.output


def test_plan_renders_the_trail(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(main, ["plan", "graph-algorithms", "--state", _state(tmp_path)])
    assert result.exit_code == 0, result.output
    assert "graph-algorithms" in result.output
    assert "the goal" in result.output


def test_plan_unknown_goal(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(main, ["plan", "quantum", "--state", _state(tmp_path)])
    assert result.exit_code == 1
    assert "unknown concept" in result.output


def test_quiz_session_studies_and_grades(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(
        main,
        ["quiz", "graph-algorithms", "--questions", "2", "--state", _state(tmp_path)],
        input="b\nb\n",  # correct answers to the first two variables questions
    )
    assert result.exit_code == 0, result.output
    assert "study" in result.output  # the concept was introduced first
    assert result.output.count("Correct.") == 2
    assert "Session over" in result.output


def test_quiz_reports_wrong_answers(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(
        main,
        ["quiz", "graph-algorithms", "--questions", "1", "--state", _state(tmp_path)],
        input="zzz\n",
    )
    assert result.exit_code == 0, result.output
    assert "Not quite" in result.output
    assert "mastery 0.00" in result.output


def test_status_without_state(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(main, ["status", "--state", _state(tmp_path)])
    assert result.exit_code == 1
    assert "sentier quiz" in result.output


def test_status_after_a_session(runner: CliRunner, tmp_path: Path) -> None:
    state = _state(tmp_path)
    runner.invoke(
        main,
        ["quiz", "graph-algorithms", "--questions", "1", "--state", state],
        input="b\n",
    )
    result = runner.invoke(main, ["status", "--state", state])
    assert result.exit_code == 0, result.output
    assert "variables" in result.output


def test_learners_have_separate_status(runner: CliRunner, tmp_path: Path) -> None:
    state = _state(tmp_path)
    runner.invoke(
        main,
        ["quiz", "dfs", "--questions", "1", "--state", state, "--learner", "alice"],
        input="b\n",
    )
    result = runner.invoke(main, ["status", "--state", state, "--learner", "bob"])
    assert "nothing attempted yet" in result.output


def test_version(runner: CliRunner) -> None:
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "sentier" in result.output
