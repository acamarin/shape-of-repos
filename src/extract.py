#!/usr/bin/env python3
"""Deterministic extractor: repo -> digest.json. No LLM. Standard library only.

Reads the repo from git (committed files at one revision), never from the working tree,
so .gitignore'd and uncommitted files are never measured.

Usage:
  python src/extract.py <github-url | local-path> [--as-of YYYY-MM-DD] [--out DIR]
Rules: SPEC.md §4 and §6.
"""
import argparse, datetime as dt, json, os, re, subprocess, tempfile, time
from pathlib import Path, PurePosixPath

VERSION = "0.2"
CONTEXT_NAMES = {"CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules",
                 ".windsurfrules", ".clinerules"}
CONTEXT_PATHS = {".github/copilot-instructions.md"}
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", ".next", "__pycache__",
             ".venv", "venv", "target", "coverage", ".astro"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock",
             "poetry.lock", "Gemfile.lock", "composer.lock", "uv.lock", "bun.lockb"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".astro", ".vue",
            ".svelte", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".c", ".h",
            ".cc", ".cpp", ".hpp", ".cs", ".swift", ".scala", ".sh", ".css",
            ".scss", ".html", ".sql", ".lua", ".dart", ".ex", ".exs", ".zig"}
DOC_EXT = {".md", ".mdx", ".rst", ".txt", ".adoc"}
DATA_EXT = {".csv", ".tsv", ".jsonl", ".json", ".yaml", ".yml", ".toml", ".xml"}
TEXT_EXT = CODE_EXT | DOC_EXT | DATA_EXT
MAX_TEXT_BYTES = 2_000_000  # larger "text" files are generated data, not reading

STALE_COMMITS = 50
ORIENT_HIGH, ORIENT_MED = 40_000, 20_000
README_MIN = 500
MAX_REFERENCED = 4

MANDATORY_RE = re.compile(r"\b(always|must|first|before|in full|required|mandatory)\b", re.I)
NEGATE_RE = re.compile(r"\b(don't|do not|never|only|avoid)\b", re.I)
READ_RE = re.compile(r"\b(read|load|open|consult)\b", re.I)  # D-009
PLACEHOLDER_RE = re.compile(r"[{}<>*]|YYYY|XXXX")
REF_RE = re.compile(r"`([^`\s]+\.[A-Za-z0-9]{1,6})`|\]\((?!https?:|#|mailto:)([^)\s#]+)\)")
IMPORT_RE = re.compile(r"(?:^|\s)@([\w./-]+\.[A-Za-z0-9]{1,6})")


def git(args, cwd, check=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if check and r.returncode:
        raise RuntimeError(r.stderr.decode(errors="ignore").strip() or f"git {args[0]} failed")
    return r.stdout


def gits(args, cwd):
    return git(args, cwd, check=False).decode(errors="ignore").strip()


def tokens_of(size: int) -> int:
    return size // 4


def is_context(rel: str) -> bool:
    return rel.split("/")[-1] in CONTEXT_NAMES or rel in CONTEXT_PATHS or rel.startswith(".cursor/rules/")


def skipped(rel: str) -> bool:
    parts = rel.split("/")
    return any(p in SKIP_DIRS for p in parts[:-1]) or parts[-1] in LOCKFILES \
        or rel.endswith((".min.js", ".map"))


def classify(rel: str) -> str:
    if is_context(rel):
        return "context"
    if rel.startswith(".github/workflows/"):
        return "ci"
    parts = rel.lower().split("/")
    ext = PurePosixPath(rel).suffix.lower()
    if ("content" in parts[:-1] or "data" in parts[:-1]) and (ext in DOC_EXT or ext in DATA_EXT):
        return "content"
    if ext in DOC_EXT or "docs" in parts[:-1]:
        return "docs"
    if ext in CODE_EXT:
        return "code"
    if ext in DATA_EXT:
        return "content"
    return "other"


class Repo:
    """One revision of a git repo, read from git objects."""

    def __init__(self, root: Path, rev: str):
        self.root, self.rev = root, rev
        out = git(["ls-tree", "-r", "-l", "-z", rev], root)
        self.files = {}  # path -> size
        for rec in out.split(b"\0"):
            if not rec:
                continue
            meta, path = rec.split(b"\t", 1)
            _mode, kind, _sha, size = meta.split()
            if kind == b"blob" and size != b"-":
                self.files[path.decode(errors="ignore")] = int(size)

    def text(self, rel: str) -> str:
        return git(["show", f"{self.rev}:{rel}"], self.root, check=False).decode(errors="ignore")


def resolve(ref: str, base: str, files: dict):
    ref = ref.strip().rstrip(".,;:")
    cands = [ref.lstrip("/")] if ref.startswith("/") else [os.path.normpath(os.path.join(base, ref)), os.path.normpath(ref)]
    for c in cands:
        if c in files:
            return c, True
    return cands[-1], False


def parse_context(rel: str, text: str, files: dict):
    refs, mandatory, imports = set(), set(), set()
    for line in text.splitlines():
        for m in IMPORT_RE.finditer(line):
            imports.add(m.group(1))
        line_refs = {a or b for a, b in REF_RE.findall(line)}
        line_refs = {r for r in line_refs if "/" in r or r.endswith((".md", ".mdx", ".csv", ".json", ".yml", ".yaml"))}
        refs |= line_refs
        if MANDATORY_RE.search(line) and READ_RE.search(line) and not NEGATE_RE.search(line):
            mandatory |= line_refs
    base = os.path.dirname(rel)
    out = {"refs": [], "mandatory": [], "imports": [], "broken": []}
    for key, items in (("imports", imports), ("mandatory", mandatory), ("refs", refs)):
        for r in sorted(items):
            if PLACEHOLDER_RE.search(r) or r.startswith(("http:", "https:")):
                continue
            path, ok = resolve(r, base, files)
            if ok:
                if path not in out[key]:
                    out[key].append(path)
            elif ("/" in r or key != "refs") and path not in out["broken"]:
                # Bare file names in prose are often generic examples: broken only if mandatory/imported.
                out["broken"].append(path)
    return out


def ci_jobs(text: str) -> int:
    n, in_jobs = 0, False
    for line in text.splitlines():
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
            continue
        if in_jobs:
            if re.match(r"^\S", line):
                in_jobs = False
            elif re.match(r"^  [A-Za-z0-9_-]+:\s*$", line):
                n += 1
    return n


def open_source(src: str, work: Path):
    """Return (root, base_rev, kind, name). Remote repos are cloned into a cache."""
    src = src.strip().strip('"\'').replace("\\ ", " ")  # pasted from Terminal: quotes or escaped spaces
    if os.path.isdir(os.path.expanduser(src)):
        root = Path(os.path.expanduser(src)).resolve()
        if not (root / ".git").exists():
            raise RuntimeError(f"{root} is not a git repository (run `git init` and commit first).")
        return root, "HEAD", "local", root.name
    m = re.match(r"^https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", src.strip())
    if not m:
        raise RuntimeError("Give a https://github.com/OWNER/REPO URL or a local folder path.")
    owner, name = m.groups()
    dest = work / f"{owner}_{name}"
    if dest.exists():
        git(["fetch", "-q", "origin"], dest)
    else:
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        r = subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
                            f"https://github.com/{owner}/{name}.git", str(dest)], capture_output=True, env=env)
        if r.returncode:
            raise RuntimeError("Clone failed. Is the repo public and the URL right?")
    return dest, "origin/HEAD", "github", f"{owner}/{name}"


def extract(src, work, as_of=None):
    root, rev, kind, name = open_source(src, work)
    if as_of:
        dt.date.fromisoformat(as_of)  # validate
        found = gits(["rev-list", "-1", "--first-parent", f"--before={as_of}T23:59:59", rev], root)  # main line only
        if not found:
            raise RuntimeError(f"No commit on or before {as_of}.")
        rev = found
    sha = gits(["rev-parse", rev], root)
    if kind == "github":  # one batched blob fetch for this revision
        git(["checkout", "-q", "--detach", sha], root)
    repo = Repo(root, sha)

    classes = {c: {"files": 0, "tokens": 0} for c in ("code", "docs", "content", "ci", "context", "other")}
    ctx_files, wf_files = [], []
    for rel, size in repo.files.items():
        if skipped(rel):
            continue
        c = classify(rel)
        ext = PurePosixPath(rel).suffix.lower()
        if c not in ("context", "ci") and (ext not in TEXT_EXT or size > MAX_TEXT_BYTES):
            continue  # binaries, assets, generated blobs: not reading
        classes[c]["files"] += 1
        classes[c]["tokens"] += tokens_of(size)
        if c == "context":
            ctx_files.append(rel)
        elif c == "ci" and ext in (".yml", ".yaml"):
            wf_files.append(rel)

    commit_time = int(gits(["log", "-1", "--format=%ct", sha], root) or time.time())
    since = dt.datetime.fromtimestamp(commit_time - 365 * 86400, dt.timezone.utc).strftime("%Y-%m-%d")
    context = []
    for rel in sorted(ctx_files):
        info = parse_context(rel, repo.text(rel), repo.files)
        last = gits(["log", "-1", "--format=%H", sha, "--", rel], root)
        behind = 0
        if last:
            scope = os.path.dirname(rel) or "."
            behind = int(gits(["rev-list", "--count", f"{last}..{sha}", "--", scope,
                               ":(exclude)*.md", ":(exclude)*.mdx"], root) or 0)
        context.append({"path": rel, "tokens": tokens_of(repo.files[rel]),
                        "root": "/" not in rel or rel in CONTEXT_PATHS,
                        "last_commit": last[:10], "commits_behind": behind, **info})

    load, referenced = {}, {}
    for c in context:
        if c["root"]:
            load[c["path"]] = c["tokens"]
            for r in c["imports"] + c["mandatory"]:
                load[r] = tokens_of(repo.files.get(r, 0))
    for c in context:
        if c["root"]:
            for r in c["refs"]:
                if r not in load and PurePosixPath(r).suffix.lower() in DOC_EXT and not skipped(r):
                    referenced[r] = tokens_of(repo.files.get(r, 0))
    top_ref = sorted(referenced.items(), key=lambda x: -x[1])[:MAX_REFERENCED]
    readme = next((p for p in repo.files if "/" not in p and p.lower().startswith("readme")), None)

    digest = {
        "tool": f"shape-of-repos {VERSION}", "repo": src if kind == "github" else name,
        "kind": kind, "sha": sha[:12], "as_of": as_of,
        "commit_date": dt.datetime.fromtimestamp(commit_time, dt.timezone.utc).strftime("%Y-%m-%d"),
        "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "classes": classes, "context": context,
        "load": {"tokens": sum(load.values()),
                 "files": [{"path": k, "tokens": v} for k, v in sorted(load.items(), key=lambda x: -x[1])]},
        "referenced": [{"path": k, "tokens": v} for k, v in top_ref],
        "readme_tokens": tokens_of(repo.files.get(readme, 0)) if readme else 0,
        "ci": {"workflows": len(wf_files), "jobs": sum(ci_jobs(repo.text(p)) for p in wf_files)},
        "contributors_12m": len(gits(["shortlog", "-sne", f"--since={since}", sha], root).splitlines()),
    }
    digest["risks"] = risks(digest)
    return digest


def risks(d: dict) -> list:
    out, lt = [], d["load"]["tokens"]
    if lt > ORIENT_MED:
        top = d["load"]["files"][0]
        out.append({"id": "R-ORIENT", "severity": "high" if lt > ORIENT_HIGH else "medium", "at": top["path"],
                    "note": f"Startup load {lt // 1000}k tokens; largest: {top['path']} {top['tokens'] // 1000}k."})
    for c in d["context"]:
        if c["broken"]:
            out.append({"id": "R-BROKEN", "severity": "high" if len(c["broken"]) >= 3 else "medium", "at": c["path"],
                        "note": f"{len(c['broken'])} missing path(s): " + ", ".join(c["broken"][:3])})
        if c["commits_behind"] > STALE_COMMITS:
            out.append({"id": "R-STALE", "severity": "medium", "at": c["path"],
                        "note": f"{c['commits_behind']} non-doc commits since last update."})
    roots = [c for c in d["context"] if c["root"]]
    if len(roots) >= 2 and not any(c["imports"] for c in roots):
        out.append({"id": "R-DUP", "severity": "medium", "at": roots[0]["path"],
                    "note": "Several root context files, no imports: " + ", ".join(c["path"] for c in roots)})
    if not roots and d["readme_tokens"] < README_MIN:
        out.append({"id": "R-ABSENT", "severity": "medium", "at": None,
                    "note": "No agent context file and a short README: agents orient by search."})
    return out


def file_name(d: dict) -> str:
    base = re.sub(r"\W+", "_", d["repo"].split("github.com/")[-1]).strip("_")
    return f"{base}@{d['sha']}.json"


def default_work() -> Path:
    p = Path(tempfile.gettempdir()) / "shape-of-repos-cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--as-of", help="measure the last commit on or before this date (YYYY-MM-DD)")
    ap.add_argument("--out", help="default: digests/ for GitHub repos, private/ for local ones")
    a = ap.parse_args()
    d = extract(a.src, default_work(), a.as_of)
    out = Path(a.out or ("digests" if d["kind"] == "github" else "private"))
    out.mkdir(parents=True, exist_ok=True)
    f = out / file_name(d)
    f.write_text(json.dumps(d, indent=1))
    print(f, f"load={d['load']['tokens']}", [r["id"] for r in d["risks"]])
