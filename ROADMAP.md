# Roadmap

Each milestone ends with a shippable result. After the first push, this file moves to GitHub milestones (D-006).

| # | Milestone | Ship | Exit test | Week |
|---|---|---|---|---|
| M0 | Foundation | SPEC v0.1, extractor, scene builder, estimator v0 | Runs on 4 public repos ✅ | 0 |
| M1 | Calibrate | Run on amd-website (local path) | V1: matches the hand-drawn scene (R-ORIENT on DECISIONS) | 1 |
| M2 | Sample | 6–8 repos, one per cell of `sample.csv`; SPEC v0.2 | Each axis changes the shape in a way you can see | 2 |
| M3 | Measure | Before/after DECISIONS split; tokens before the first edit | V2 + V3 pass. First measured dollar case | 3 |
| M4 | Render + publish | Open SVG renderer; monthly Action; Pages gallery; `/lab/shape-of-repos` on the AMD site | Someone else can use it without you | 4 |
| M5 | Tell it | Write-up "The shape of confusion"; send it to GitHub Next; add it to the Diagnostic offer | 3 conversations started (interviews, GitHub, a prospect) | 5 |

Running all weeks: 2 interview questions (waste words, product truth), and the estimator in interviews.

Kill criterion: if V2 fails on 3 repos, stop scaling and write up what you learned.
