"""Command-line interface."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from sentier import __version__
from sentier.content import BUILTIN_PACKS, ContentPack
from sentier.engine import Activity, Engine
from sentier.errors import GenerationError, SentierError
from sentier.llm import generate_question
from sentier.planner import build_plan
from sentier.state import LearnerStore

UTC = timezone.utc

_DEFAULT_PACK = BUILTIN_PACKS / "python-foundations"
_DEFAULT_STATE = Path("state/learners.sqlite3")

_pack_option = click.option(
    "--pack",
    "pack_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help=f"Content pack directory (default: built-in {_DEFAULT_PACK.name}).",
)
_state_option = click.option(
    "--state",
    "state_path",
    type=click.Path(path_type=Path),
    default=_DEFAULT_STATE,
    show_default=True,
    help="Learner state database.",
)
_learner_option = click.option("--learner", default="default", show_default=True)


def _load(pack_dir: Path | None) -> ContentPack:
    return ContentPack.load(pack_dir or _DEFAULT_PACK)


@click.group(help="sentier — the trail through what you don't know yet.")
@click.version_option(__version__, prog_name="sentier")
def main() -> None: ...


@main.command(help="Show the learning trail from your current mastery to GOAL.")
@click.argument("goal")
@_pack_option
@_state_option
@_learner_option
def plan(goal: str, pack_dir: Path | None, state_path: Path, learner: str) -> None:
    console = Console()
    try:
        pack = _load(pack_dir)
        with LearnerStore(state_path, learner) as store:
            steps = build_plan(pack, store, goal)
    except SentierError as exc:
        raise click.ClickException(str(exc)) from exc

    if not steps:
        console.print(f"[bold green]{goal}[/] is already mastered — nothing to plan.")
        return
    table = Table(title=f"trail to {goal} · {len(steps)} step(s)")
    table.add_column("#", justify="right")
    table.add_column("concept")
    table.add_column("why it's on the trail")
    table.add_column("mastery", justify="right")
    for index, step in enumerate(steps, 1):
        table.add_row(str(index), step.title, step.reason, f"{step.mastery:.2f}")
    console.print(table)


@main.command(help="An adaptive session working toward GOAL.")
@click.argument("goal")
@click.option("--questions", "max_questions", default=5, show_default=True, type=int)
@click.option("--fresh", is_flag=True, help="Generate new questions with the Anthropic API.")
@_pack_option
@_state_option
@_learner_option
def quiz(
    goal: str,
    max_questions: int,
    fresh: bool,
    pack_dir: Path | None,
    state_path: Path,
    learner: str,
) -> None:
    console = Console()
    try:
        pack = _load(pack_dir)
        pack.concept(goal)
    except SentierError as exc:
        raise click.ClickException(str(exc)) from exc

    with LearnerStore(state_path, learner) as store:
        engine = Engine(pack, store)
        asked = 0
        while asked < max_questions:
            activity = engine.next_activity(goal, datetime.now(UTC))
            if activity.kind == "done":
                console.print(f"[bold green]Trail complete — {goal} is mastered.[/]")
                return
            if activity.kind == "study":
                _show_study(console, activity)
                continue
            asked += 1
            _ask(console, engine, activity, fresh)
        remaining = len(engine.next_activity(goal, datetime.now(UTC)).plan)
        console.print(
            f"\nSession over — [bold]{remaining}[/] step(s) left on the trail. "
            "Run `sentier status` to see your mastery."
        )


def _show_study(console: Console, activity: Activity) -> None:
    assert activity.concept is not None
    concept = activity.concept
    body = concept.summary.strip()
    if concept.resources:
        body += "\n\n" + "\n".join(f"→ {resource}" for resource in concept.resources)
    console.print(Panel(body, title=f"study · {concept.title}", border_style="cyan"))


def _ask(console: Console, engine: Engine, activity: Activity, fresh: bool) -> None:
    assert activity.concept is not None and activity.question is not None
    concept, question = activity.concept, activity.question
    if fresh:
        try:
            question = generate_question(concept)
        except GenerationError as exc:
            console.print(f"[dim]fresh question unavailable ({exc}); using the bank[/]")

    label = "review" if activity.kind == "review" else "quiz"
    console.print(f"\n[bold magenta]{label} · {concept.title}[/]")
    console.print(question.prompt)
    for key in sorted(question.choices):
        console.print(f"  {key}) {question.choices[key]}")

    answer = click.prompt("your answer", default="", show_default=False)
    feedback = engine.submit(concept, question, answer, datetime.now(UTC))
    if feedback.correct:
        console.print("[bold green]Correct.[/]", end=" ")
    else:
        console.print(f"[bold red]Not quite[/] — expected {feedback.expected}.", end=" ")
    if feedback.explanation:
        console.print(feedback.explanation, end=" ")
    console.print(
        f"[dim](mastery {feedback.mastery_before:.2f} → {feedback.mastery_after:.2f}"
        + (", mastered ✓)" if feedback.mastered else ")")
    )


@main.command(help="Your mastery across everything attempted, and due reviews.")
@_state_option
@_learner_option
def status(state_path: Path, learner: str) -> None:
    console = Console()
    if not state_path.exists():
        raise click.ClickException(f"no state at {state_path} — start with `sentier quiz GOAL`")
    with LearnerStore(state_path, learner) as store:
        rows = store.snapshot()
        due = store.due_reviews(datetime.now(UTC))
    if not rows:
        console.print("nothing attempted yet — start with `sentier quiz GOAL`")
        return
    table = Table(title=f"mastery · {learner}")
    for column in ("concept", "mastery", "attempts", "correct"):
        table.add_column(column, justify="right" if column != "concept" else "left")
    for row in rows:
        style = "green" if row["score"] >= 0.8 else "yellow" if row["score"] >= 0.4 else "red"
        table.add_row(
            row["concept"],
            f"[{style}]{row['score']:.2f}[/]",
            str(row["attempts"]),
            str(row["correct"]),
        )
    console.print(table)
    if due:
        console.print(f"[bold]{len(due)}[/] review(s) due — they'll come first in your next quiz.")


@main.command(help="Validate a content pack: ids, prerequisites, cycles, questions.")
@click.argument("pack_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
def validate(pack_dir: Path) -> None:
    try:
        pack = ContentPack.load(pack_dir)
    except SentierError as exc:
        raise click.ClickException(str(exc)) from exc
    questions = sum(len(concept.questions) for concept in pack.concepts.values())
    roots = sorted(cid for cid, c in pack.concepts.items() if not c.prerequisites)
    click.echo(
        f"ok: {pack.manifest.name} v{pack.manifest.version} — "
        f"{len(pack.concepts)} concepts, {questions} questions, roots: {', '.join(roots)}"
    )


if __name__ == "__main__":
    main()
