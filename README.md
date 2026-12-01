# Shape of repos

Draw what it costs a human or a coding agent to read a repo well enough to act on it. The drawing uses The Shape of Clarity (TSC) notation.

Clear thinking pays dividends. Confusion has a cost too: this tool shows where.

## Use

```sh
python src/extract.py https://github.com/OWNER/REPO   # -> digests/OWNER_REPO@SHA.json  (no LLM)
python src/to_scene.py digests/OWNER_REPO@SHA.json    # -> scenes/…json  (TSC scene)
python src/extract.py ../my-private-repo --out private/   # private repos: output stays local
```

Python 3.10+, standard library only.

| Path | What |
|---|---|
| `SPEC.md` | Terms, encoding, risk rules. The source of truth. |
| `ROADMAP.md` · `DECISIONS.md` | Plan and one-line decisions |
| `sample.csv` | The repo sample and its variation axes |
| `src/` | Extractor, scene builder, judge prompt |
| `estimator/` | Confusion cost estimator (one HTML file) |

## Access

* Public repo. `main` is protected: changes go through PRs, and force-push is off.
* Contributions: issues are open. PRs come from forks. The owner reviews them (`CODEOWNERS`).
* No secrets are in the repo. CI uses `GITHUB_TOKEN` with `contents: read`.
* Private repos and client data never go into this repo. Use `--out private/` (git-ignored).

## License

Proposed, see D-003: code under Apache-2.0. `SPEC.md` and the TSC glyph definitions under CC BY 4.0. © Alejandro Marin.
