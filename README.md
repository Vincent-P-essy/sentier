# sentier

> *sentier* — French for "trail". State a learning goal; sentier plans the
> prerequisite trail through a knowledge graph, probes what you actually
> know, and re-routes around the gaps.

[![CI](https://github.com/Vincent-P-essy/sentier/actions/workflows/ci.yml/badge.svg)](https://github.com/Vincent-P-essy/sentier/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![Checked with mypy --strict](https://img.shields.io/badge/mypy-strict-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

An adaptive tutor needs three honest parts: a **knowledge graph** that knows
what depends on what, a **mastery model** that turns answers into evidence,
and a **planner** that trusts the evidence over the syllabus. sentier is
those three parts, built small and testable: the graph is YAML you can
review, the mastery math fits in one line, and the "adaptivity" is an
emergent property you can watch in a unit test — not a black box.

## Execution preview

![sentier execution](docs/screenshots/execution.png)

Local execution of `sentier plan bfs`. The input and output shown come from the repository example or test fixtures. [Verification](docs/verification.md).

## The five-minute demo (real output)

Ask for the trail to a goal — every step carries its *why*:

```
$ sentier plan graph-algorithms
                    trail to graph-algorithms · 10 step(s)
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┓
┃  # ┃ concept                   ┃ why it's on the trail            ┃ mastery ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━┩
│  1 │ Variables and binding     │ prerequisite of control-flow     │    0.00 │
│  2 │ Control flow              │ prerequisite of functions        │    0.00 │
│  3 │ Functions                 │ prerequisite of recursion        │    0.00 │
│  4 │ Lists                     │ prerequisite of bfs              │    0.00 │
│  5 │ Dictionaries              │ prerequisite of graphs-repr      │    0.00 │
│  6 │ Graph representation      │ prerequisite of bfs              │    0.00 │
│  7 │ Breadth-first search      │ prerequisite of graph-algorithms │    0.00 │
│  8 │ Recursion                 │ prerequisite of dfs              │    0.00 │
│  9 │ Depth-first search        │ prerequisite of graph-algorithms │    0.00 │
│ 10 │ Choosing graph algorithms │ the goal                         │    0.00 │
└────┴───────────────────────────┴──────────────────────────────────┴─────────┘
```

Then work the trail — each concept is introduced once, quizzed until
mastered, and every answer moves a number you can see:

```
$ sentier quiz graph-algorithms
╭─────────────────────── study · Variables and binding ───────────────────────╮
│ A variable is a name bound to a value. Assignment rebinds the name; it      │
│ never copies the value. Two names can point at the same object, so          │
│ mutating through one is visible through the other.                          │
│ → Python tutorial §3 (docs.python.org)                                      │
╰──────────────────────────────────────────────────────────────────────────────╯

quiz · Variables and binding
After `a = [1, 2]`, `b = a`, `b.append(3)` — what is `len(a)`?
  a) 2
  b) 3
  c) it raises an error
your answer: b
Correct. `b = a` binds a second name to the same list; there is only one
list. (mastery 0.00 → 0.35)
```

And the part that makes it *adaptive*: mastery decays trust. Fail a review
of recursion and the trail silently re-routes through recursion before it
lets you back at depth-first search. That exact scenario is an automated
test, not a slide: [`test_failed_review_reroutes_the_trail`](tests/test_engine.py).

## How it works

```mermaid
flowchart LR
    G[goal] --> C["prerequisite closure<br/>+ topological order"]
    M[("SQLite<br/>mastery + event log")] --> F["filter: keep steps<br/>below mastery 0.8"]
    C --> F
    F --> T["the trail"]
    T --> Q["study once,<br/>then quiz"]
    R["overdue reviews<br/>(spaced repetition)"] -->|come first| Q
    Q -->|"answer → EWMA update"| M
    M -->|"recomputed every step"| F
```

- **Mastery** is an exponentially weighted moving average:
  `m' = m + 0.35 · (result − m)` — pulled toward 1 on a correct answer,
  toward 0 on a miss. Four straight correct answers cross the 0.8 mastery
  threshold; one miss drops you back below it. A teacher could check this
  math on paper, which is the point.
- **Reviews** are scheduled at `1 + mastery² × 13` days — shaky concepts
  come back tomorrow, solid ones in two weeks — and overdue reviews always
  outrank new material.
- **Re-routing is emergent.** The plan is recomputed from current mastery at
  every step; nothing special-cases "gaps". A lapsed prerequisite simply
  fails its review, falls below threshold, and is back on the trail ahead of
  everything that depends on it.

## Content packs

A pack is a directory of YAML files — one concept per file — validated hard
at load time (unique ids, no dangling prerequisites, no cycles, well-formed
questions):

```yaml
id: dfs
title: Depth-first search
summary: >
  Go as deep as possible before backtracking — recursion, or an explicit
  stack. A visited set is what prevents infinite loops on cycles.
prerequisites: [graphs-repr, recursion]
questions:
  - id: dfs-iterative
    kind: mcq
    prompt: "Iterative DFS replaces the recursion with…"
    choices: {a: a FIFO queue, b: a stack, c: a min-heap}
    answer: b
    explanation: Last discovered, first explored — a stack's discipline.
```

The built-in pack, `python-foundations`, is a 14-concept DAG from variables
to *choosing the right graph algorithm*, with 30 authored questions. Lint
any pack with `sentier validate <dir>`; bring your own with `--pack`.

## Optional: fresh questions from an LLM

`sentier quiz --fresh` asks the Anthropic API to synthesise a new question
for the current concept. Generated questions pass through the **same schema
and semantic validation as authored content** (an MCQ whose answer isn't a
choice key is rejected, not asked), and any failure falls back to the bank.
sentier is offline-first: no key, no flag, no difference.

## Quickstart

```sh
pip install git+https://github.com/Vincent-P-essy/sentier

sentier plan graph-algorithms        # the trail, with reasons
sentier quiz graph-algorithms        # an adaptive session (5 questions)
sentier status                       # mastery table + due reviews
sentier validate my-pack/            # lint your own content
```

State lives in `state/learners.sqlite3` (`--state` to move it, `--learner`
for multiple people in one file).

## Design decisions

- **The graph is files, not a graph database.** A 14-node DAG (or a
  400-node one) doesn't need Neo4j; it needs review, versioning and
  validation — which git and YAML already do. The day a pack outgrows
  memory, the `ContentPack` interface is the seam to put a database behind.
- **One explainable number over a fancier learner model.** BKT/IRT estimate
  more faithfully but explain less readably; the EWMA is legible to
  learners and testable to the digit. The mastery module is the seam if the
  model ever needs upgrading.
- **Recompute, don't patch.** Plans are cheap to rebuild from evidence, so
  sentier never mutates a stored plan — that's what makes gap injection a
  one-line consequence instead of a subsystem.
- **Reviews outrank novelty.** Retention is the product; the queue order
  says so.

## Tests

60 offline tests (~0.5 s): pack validation failure modes, graph closure and
deterministic ordering, exact mastery math, learner isolation, the flagship
re-routing scenario, and a 400-step **simulated learner** who is weak at
recursion and still reaches the goal — with measurably more attempts spent
exactly where they were weak. `mypy --strict`, ruff, coverage gate in CI on
3.11–3.13.

## Limits

- Two question kinds (MCQ, short answer) — no free-text grading yet; that's
  where the LLM integration goes next.
- The mastery model ignores question difficulty and guessing; deliberate,
  documented, and isolated behind one module.
- One built-in pack. The format is the invitation.

## License

[MIT](LICENSE) — © Vincent Plessy
