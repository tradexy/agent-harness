# agent-harness

Rule reconciliation and context hygiene for AI coding agents working in large monorepos.

![ci](https://github.com/tradexy/agent-harness/actions/workflows/ci.yml/badge.svg)

## The problem

A coding agent reads instructions from several places at once: a team `CLAUDE.md`, per-developer guidance, team memory, individual memory, and repository rules such as review checks and CI. In a monorepo these drift.

Two things then happen. Rules get duplicated, so the same instruction is paid for in tokens on every turn. And rules start to contradict each other — *always update the lockfile* sitting next to *never touch the lockfile* — so the model has to satisfy both and output quality drops.

This repository is the small tool I use to keep that rule set honest, run as a monthly pass and in CI.

## What it does

`scripts/reconcile_rules.py` collects every rule from the places an agent actually reads, then reports:

- **Duplicates** — the same rule repeated across files
- **Contradictions** — a positive rule and a negative rule covering the same ground, scored by keyword overlap

Exit code is non-zero when anything is found, so CI fails when the rule set drifts.

```console
$ python scripts/reconcile_rules.py examples/messy
Scanned 2 rule file(s), found 7 rules.

Duplicates (2):
  - Run the full test suite before committing.
    examples/messy/CLAUDE.md:4  ==  examples/messy/CLAUDE.md:3
  ...

Possible contradictions (1):
  - Never add a dependency without updating the lockfile.  (examples/messy/CLAUDE.md:5)
    vs Always add a dependency without updating the lockfile.  (examples/messy/.claude/memory/team.md:5)  overlap=0.8
```

## Layout

```
scripts/reconcile_rules.py   rule collector and analyser
templates/CLAUDE.md          short, non-duplicated starter rule set
examples/clean               a consistent rule set — passes
examples/messy               duplicates and a contradiction — fails
tests/                       unit tests for both paths
.github/workflows/ci.yml     tests, plus asserts both examples behave
```

## Design notes

- **Cheap to run.** Standard library only at runtime; `pytest` only for tests.
- **CI-first.** Non-zero exit on drift, so a rule change can't quietly rot.
- **Conservative conflict detection.** Only opposite-polarity rules with high keyword overlap are flagged, because false positives erode trust in the check.
- **Sources are explicit.** Every finding points at `file:line`, so the fix is obvious.

## Usage

```bash
python scripts/reconcile_rules.py .            # report
python scripts/reconcile_rules.py . --json     # machine-readable
python scripts/reconcile_rules.py . --strict   # fail on contradictions only
python -m pytest -q                            # tests
```

## Why this exists

Consolidating a toolchain from three AI coding assistants to one, scoping context to a 4-million-line monorepo, and reconciling rules across `CLAUDE.md`, team and individual memory cut token usage by 30% and lifted pull-request pass rates by 20% for a 15-developer team. The consolidation was the easy part; keeping the rule set from drifting back was the part that needed tooling.

## Licence

MIT
