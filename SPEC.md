# SPEC v0.1 · Shape of the repo

Status: draft, to change. Owner: Alejandro Marin. Notation: The Shape of Clarity (TSC).

## 1. Question

How much does it cost a human or an agent to read this repo well enough to act correctly? Which part of that cost comes from confusion and not from the task?

## 2. Terms

| Term | Definition | Unit (agent / human) |
|---|---|---|
| Legibility cost `L` | `O + C + E` for one task | tokens or $ / minutes |
| Orientation `O` | Load read before the first correct action | tokens / minutes |
| Carry `C` | Load that stays in context and is sent again on each turn: `load × turns` | tokens |
| Error `E` | `P(acts on stale or conflicting truth) × rework` | $ / hours |
| Load | Unique tokens read at startup: root context files + `@imports` + mandatory reads | tokens |
| Signal share `s` | Part of the load that the task needs (estimated) | 0–1 |
| **Over-cost** | `(1 − s) × (O + C) + E`. This is the cost of confusion. | $ |

Rule: we report over-cost, not total cost. Total cost depends on the task. Over-cost depends on the repo.

Token estimate: `bytes / 4`. This is approximate. Replace it with a tokenizer count when the precision matters.

## 3. Pipeline

```
repo URL or path (+ as-of date) ─▶ extract.py ─▶ digest.json ─▶ to_scene.py ─▶ scene.json ─▶ render (app/ SVG, or Shape of Shapes)
             (no LLM)       (~1–2k tok)    (rules §5–6)                  ▲
                                           judge.md (LLM, optional) ─────┘  adds `unverified` items only
```

* Cache key = repo + commit SHA. The same SHA gives the same scene.
* The LLM never reads the repo. It reads only the digest.

## 4. Digest fields

| Field | Source |
|---|---|
| `repo`, `sha`, `extracted_at` | git |
| `classes.{code,docs,content,ci,context,other}.{files,tokens}` | path + extension rules |
| `context[]`: `path, tokens, root, refs[], imports[], mandatory[], broken[], last_commit, commits_behind` | context-file parser |
| `load.tokens`, `load.files[]` | root context + imports + mandatory |
| `readme_tokens` | README* at root |
| `ci.workflows`, `ci.jobs` | `.github/workflows/*.yml` |
| `contributors_12m` | `git shortlog` |
| `risks[]` | §6 rules |

Context files: `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `.github/copilot-instructions.md`, `.cursor/rules/*`. A context file at the root is auto-loaded. A nested one is conditional.

## 5. Encoding: repo → TSC glyphs

| Repo element | Glyph | Rule |
|---|---|---|
| Root context file | node, band TRUTH | 1 node per file |
| Mandatory read or `@import` | node, band TRUTH | 1 node per file |
| Doc linked from root instructions | node, band TRUTH, pale | up to 4 largest, dashed arrow |
| Other docs | node, band TRUTH, pale | 1 aggregate node |
| Content / data | node, band DATA | 1 aggregate node |
| Code | node, band BUILD | 1 aggregate node |
| CI jobs | cluster, band BUILD | `items = jobs` |
| Coding agent | actor `role: actor` | always present |
| Maintainer | actor `role: facilitator` | always present |
| Contributors (12 months) | team | `members = min(n, 6)`. Omit it if n ≤ 1 |
| Auto-load / mandatory read | arrow node → agent | `weight = 1 + 2 × share_of_load` (max 2.4) |
| Conditional reference | arrow node → agent | `dashed: true` |
| Agent edits | arrow agent → code | `label: "edits"` |

**Position**

* `v` band: TRUTH 0–3, BUILD 4–6, DATA 7–10.
* `u` = flow order inside the band, 0 → 10 (source → output).

**Size:** `size = 0.3 + 0.7 × √(tokens / max_tokens_in_scene)`. The area grows with tokens. The floor keeps small files visible.

**Facing:** agents face what they read: the weighted centre of the files whose arrows point at them (weight = arrow weight; dashed = 0.5). An agent that reads nothing faces what it acts on (its first outgoing arrow), and otherwise the code. Scenes from this tool set no `heading`; facing is derived.

**3D:** agents and teams are the Shape of Shapes dart (same model, light and shading). The canvas is a turntable: it rotates around the vertical axis only, and the camera stays at the isometric angle. Labels stay level.

**Label:** `name · Nk` (N = tokens / 1000, rounded).

**State:** facts from the deterministic layer are solid. Items from the LLM are `state: "unverified"`.

## 6. Over-cost risks (v0 thresholds, to calibrate)

| ID | Layer | Trigger | Severity |
|---|---|---|---|
| R-ORIENT | det. | load > 20k tokens (≈10% of a 200k window) | high if > 40k |
| R-BROKEN | det. | a context file points to a path that does not exist | medium (high if ≥ 3) |
| R-STALE | det. | > 50 non-doc commits since the context file last changed | medium |
| R-DUP | det. | 2+ root context files, and none imports another | medium |
| R-ABSENT | det. | no context file, and README < 500 tokens | medium |
| R-CONFLICT | LLM | two sources give different rules on the same subject | `unverified` |

Why the load threshold matters: model accuracy falls as input grows ("context rot"). Large loads cost quality, not only money.

## 7. Validation

* **V1. Reproduce:** the generated amd-website scene must match the hand-drawn scene on its main finding (R-ORIENT on DECISIONS).
* **V2. Predict:** a repo with R-ORIENT high must show higher measured tokens before the first edit than a repo without it. Test on 3 repos.
* **V3. Intervene:** amd-website before and after the DECISIONS split must show lower load, and no loss in task success.
