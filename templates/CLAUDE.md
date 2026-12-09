# Project rules

Keep this file short. Every line is context the model reads on every turn;
duplicated or contradictory rules cost tokens and produce inconsistent output.

## Build and test

- Run `make test` before proposing a commit.
- Use `pytest -q` for Python changes and `npm test` for the web app.

## Code style

- Prefer small, reviewable diffs over broad refactors in the same change.
- Keep public functions typed and documented with a one-line summary.

## Boundaries

- Never commit secrets, tokens or customer data, including in fixtures.
- Do not add a dependency without updating the lockfile in the same commit.

## Memory

- Team memory lives in `.claude/memory/team.md`; individual notes go in
  `.claude/memory/<handle>.md`.
- Run `python scripts/reconcile_rules.py .` before changing any rule file.
