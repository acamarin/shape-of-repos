# AGENTS.md

Purpose: measure and draw repo legibility cost (SPEC.md §1–2). The project dogfoods its own rules, so keep this file under 500 tokens.

## Commands
- `python3 src/app.py` → local app at http://127.0.0.1:8765
- `python src/extract.py <url|path> [--as-of DATE]` → `digests/` or `private/`
- `python src/to_scene.py <digest>` → `scenes/`
- Check the estimator: open `estimator/index.html`

## Rules
- Read `SPEC.md` only for the section that the task needs. Don't read `digests/` or `scenes/` in full; use `jq` or a script.
- When a rule changes, change `SPEC.md` in the same commit, and add one line to `DECISIONS.md`.
- Python standard library only (D-005).
- Never write private repo output outside `private/`.
- Labels and notes in scenes follow Simplified Technical English.
