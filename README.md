# Shape of repos

Draw what it costs a human or a coding agent to read a repo well enough to act on it. The drawing uses [The Shape of Clarity](https://www.alejandromarin.design/thinking/the-shape-of-clarity/) (TSC) notation.

Clear thinking pays dividends. Confusion has a cost too: this tool shows where.

![Shape of repos drawing withastro/astro: the coding agent, the files it must read before it starts (2,243 tokens), the code, the docs, the checks, and the people](docs/screenshot.png)

*The app on [withastro/astro](https://github.com/withastro/astro) at commit 009ec24. The marks come from [The Shape of Clarity](https://www.alejandromarin.design/thinking/the-shape-of-clarity/): see the notation and its rules there.*

## Use

```sh
python3 src/app.py        # opens http://127.0.0.1:8765 : paste a GitHub URL or a local folder path
```

The app runs only on your machine. Nothing is uploaded, and there is no account. It opens on an example (agentsmd/agents.md); paste your own repo to replace it. The drawing is a canvas: drag to rotate, Shift-drag to pan, ⌘/Ctrl-scroll to zoom, keys Q/E, +/−, arrows, F, 0. Hover a mark for details, click the agent to estimate the cost, pin a baseline to compare two versions (use **As of** for an earlier date), and download a report (HTML) or the data (JSON).

Command line, same rules:

```sh
python3 src/extract.py https://github.com/OWNER/REPO [--as-of YYYY-MM-DD]   # -> digests/
python3 src/extract.py ~/code/my-repo                                      # -> private/ (git-ignored)
python3 src/to_scene.py digests/<file>.json                                # -> scenes/ (Shape of Shapes format)
```

Python 3.8+, standard library only. The tool reads committed files at one revision, never your working tree: ignored and uncommitted files are never measured.

| Path | What |
|---|---|
| `SPEC.md` | Terms, encoding, risk rules. The source of truth. |
| `ROADMAP.md` · `DECISIONS.md` | Plan and one-line decisions |
| `sample.csv` | The repo sample and its variation axes |
| `src/` | Extractor, scene builder, local app server, judge prompt |
| `app/` | The interface (one HTML file, open SVG renderer) |
| `estimator/` | Confusion cost estimator (one HTML file) |
| `docs/` | README screenshot |

## Access

* Public repo. `main` is protected: changes go through PRs, and force-push is off.
* Contributions: issues are open. PRs come from forks. The owner reviews them (`CODEOWNERS`).
* No secrets are in the repo. CI uses `GITHUB_TOKEN` with `contents: read`.
* Private repos and client data never go into this repo. Use `--out private/` (git-ignored).

## License

Code: Apache-2.0 (`LICENSE`, `NOTICE`). Spec and notation glyphs: CC BY 4.0 (`LICENSE-SPEC.md`). © 2026 Alejandro Marin.
If you use or adapt it, please credit: *Shape of repos / The Shape of Clarity, by Alejandro Marin*.
