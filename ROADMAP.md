# Roadmap

Each milestone ends with a shippable result. After the first push, this file moves to GitHub milestones (D-006).
Status on 2026-12-01: v0.2 works locally. Nothing is public yet.

| # | Milestone | Ship | Exit test | Status |
|---|---|---|---|---|
| M0 | Foundation | SPEC v0.1, extractor, scene builder, estimator v0 | Runs on 4 public repos | ✅ |
| M1 | Calibrate | Run on amd-website, before and after the DECISIONS split | V1: matches the hand-drawn scene (R-ORIENT on DECISIONS) | 🟡 structure done (68k → 15k); run Test 01 in the app (`As of 2026-11-23`) |
| M2 | Sample | 6–8 repos, one per cell of `sample.csv`; SPEC v0.2 | Each axis changes the shape in a way you can see | 🟡 4 of 8 cells |
| M3 | Measure | Tokens before the first edit, in real sessions, before and after | V2 + V3 pass. First measured dollar case | ⬜ |
| M4 | Build + publish | Local app, open renderer, AMD branding, licences ✅. First push to GitHub; Pages demo; `/lab/` page on the AMD site | Someone else can run it without you | 🟡 code ready, repo empty on GitHub |
| M4b | Article | "The shape of the repo" EN+FR on branch `thinking/the-shape-of-the-repo` | Figures rendered, repo public, then publish | 🟡 drafts done |
| M5 | Tell it | Send to GitHub Next; add to the Diagnostic offer; post | 3 conversations started (interviews, GitHub, a prospect) | ⬜ |

Running all weeks: 2 interview questions (waste words, product truth), and the estimator in interviews.

Open until final delivery: the **estimator**. It runs in the app (`/estimator/`) and as a private claude.ai page. Done when it is hosted publicly and the article links to it.

Kill criterion: if V2 fails on 3 repos, stop scaling and write up what you learned.

Next three actions:
1. Push `main`, then merge the v0.2 pull request (accepts D-003 licences).
2. Run Test 01 in the app and save the report.
3. Render the two article figures; publish the article.
