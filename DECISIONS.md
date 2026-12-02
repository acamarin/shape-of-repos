# Decisions

One line each, newest at the bottom. Status: ✅ in effect · ❓ needs owner.

| ID | Date | Decision | Status |
|---|---|---|---|
| D-001 | 2026-12-01 | Lead with confusion (over-cost), not with token savings. | ✅ |
| D-002 | 2026-12-01 | The LLM reads digests only, never the repo. Its output is `unverified`. | ✅ |
| D-003 | 2026-12-01 | Code under Apache-2.0 with a NOTICE (credit travels with copies). Spec and glyphs under CC BY 4.0, like the TSC article. | ✅ accepted 2026-12-01: LICENSE, NOTICE and LICENSE-SPEC.md on `main` (eca284d) |
| D-004 | 2026-12-01 | Build an open SVG renderer for the TSC subset. Shape of Shapes stays private. | ✅ v0 in `app/index.html` |
| D-005 | 2026-12-01 | Python standard library only, until a dependency earns its place. | ✅ |
| D-006 | 2026-12-01 | Docs = SPEC, ROADMAP, DECISIONS. After the first push, the roadmap moves to GitHub milestones. | ✅ |
| D-007 | 2026-12-01 | AGENTS.md is the source. CLAUDE.md only imports it (this avoids R-DUP). | ✅ |
| D-008 | 2026-12-01 | Repo: public `acamarin/shape-of-repos`, separate from the website repo. The site uses only built outputs. | ✅ |
| D-009 | 2026-12-01 | Mandatory-read verbs are read/load/open/consult only. Ignore negated lines and template paths. | ✅ |
| D-010 | 2026-12-01 | Local-first app: Python serves the UI on 127.0.0.1 and runs the same extractor. One rules source, no hosting, nothing stored but local files. | ✅ |
| D-011 | 2026-12-01 | Read repos from git objects at one revision (`ls-tree`, `show`), never the working tree. Enables `--as-of` and keeps ignored files out. | ✅ |
| D-012 | 2026-12-01 | The app and estimator wear the AMD Design System (cream, glass, ink, one yellow, Inter only). Brand marks stay outside the open licences. | ✅ |
| D-013 | 2026-12-02 | Agents face what they read (derived, not stored). 3D marks reuse the Shape of Shapes dart, light and painter's order; turntable camera only. | ✅ |
