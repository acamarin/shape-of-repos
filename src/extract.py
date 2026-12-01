#!/usr/bin/env python3
"""Deterministic extractor: repo -> digest.json. No LLM. Stdlib only.

Usage:
  python src/extract.py <github-url-or-local-path> [--out digests/]
Rules: see SPEC.md §4 and §6.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

CONTEXT_NAMES = {"CLAUDE.md", "AGENTS.md", "GEMINI.md", ".cursorrules",
                 ".windsurfrules", ".clinerules"}
CONTEXT_PATHS = {".github/copilot-instructions.md"}
SKIP_DIRS = {".git", "node_modules", "dist", "build", "vendor", ".next",
             "__pycache__", ".venv", "venv", "target", "coverage", ".astro"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock",
             "poetry.lock", "Gemfile.lock", "composer.lock", "uv.lock", "bun.lockb"}
CODE_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".astro", ".vue",
            ".svelte", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".c", ".h",
            ".cc", ".cpp", ".hpp", ".cs", ".swift", ".scala", ".sh", ".css",
            ".scss", ".html", ".sql", ".lua", ".dart", ".ex", ".exs", ".zig"}
DOC_EXT = {".md", ".mdx", ".rst", ".txt", ".adoc"}
DATA_EXT = {".csv", ".tsv", ".jsonl", ".json", ".yaml", ".yml", ".toml", ".xml"}

STALE_COMMITS = 50
ORIENT_HIGH, ORIENT_MED = 40_000, 20_000
README_MIN = 500

MANDATORY_RE = re.compile(r"\b(always|must|first|before|in full|required|mandatory)\b", re.I)
NEGATE_RE = re.compile(r"\b(don't|do not|never|only|avoid)\b", re.I)
READ_RE = re.compile(r"\b(read|load|open|consult|review|check)\b", re.I)
REF_RE = re.compile(r"`([^`\s]+\.[A-Za-z0-9]{1,6})`|\]\((?!https?:|#|mailto:)([^)\s#]+)\)")
IMPORT_RE = re.compile(r"(?:^|\s)@([\w./-]+\.[A-Za-z0-9]{1,6})")


def sh(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True).stdout.strip()


def tokens(p: Path) -> int:
    try:
        return p.stat().st_size // 4
    except OSError:
        return 0


def is_text(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            return b"\0" not in f.read(8192)
    except OSError:
        return False


def is_context(rel: str) -> bool:
    name = rel.split("/")[-1]
    return name in CONTEXT_NAMES or rel in CONTEXT_PATHS or rel.startswith(".cursor/rules/")


def classify(rel: str, p: Path) -> str:
    if is_context(rel):
        return "context"
    if rel.startswith(".github/workflows/"):
        return "ci"
    parts = rel.lower().split("/")
    ext = p.suffix.lower()
    if ("content" in parts[:-1] or "data" in parts[:-1]) and (ext in DOC_EXT or ext in DATA_EXT):
        return "content"
    if ext in DOC_EXT or "docs" in parts[:-1]:
        return "docs"
    if ext in CODE_EXT:
        return "code"
    if ext in DATA_EXT:
        return "content"
    return "other"


def resolve(ref: str, base: Path, root: Path):
    ref = ref.strip().rstrip(".,;:")
    if ref.startswith("/"):
        return root / ref.lstrip("/")
    cand = (base / ref)
    return cand if cand.exists() else root / ref


def parse_context(p: Path, root: Path):
    text = p.read_text(errors="ignore")
    refs, mandatory, imports = set(), set(), set()
    for line in text.splitlines():
        for m in IMPORT_RE.finditer(line):
            imports.add(m.group(1))
        line_refs = {a or b for a, b in REF_RE.findall(line)}
        line_refs = {r for r in line_refs if "/" in r or r.endswith((".md", ".mdx", ".csv", ".json", ".yml", ".yaml"))}
        refs |= line_refs
        if MANDATORY_RE.search(line) and READ_RE.search(line) and not NEGATE_RE.search(line):
            mandatory |= line_refs
    out = {"refs": [], "mandatory": [], "imports": [], "broken": []}
    for key, items in (("refs", refs), ("mandatory", mandatory), ("imports", imports)):
        for r in sorted(items):
            tgt = resolve(r, p.parent, root)
            try:
                rel = tgt.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                continue
            if tgt.exists():
                out[key].append(rel)
            # Bare file names in prose are often generic examples ("update your
            # package-lock.json"). Count them as broken only when mandatory or imported.
            elif "/" in r or key != "refs":
                if rel not in out["broken"]:
                    out["broken"].append(rel)
    return out


def ci_jobs(p: Path) -> int:
    n, in_jobs = 0, False
    for line in p.read_text(errors="ignore").splitlines():
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
            continue
        if in_jobs:
            if re.match(r"^\S", line):
                in_jobs = False
            elif re.match(r"^  [A-Za-z0-9_-]+:\s*$", line):
                n += 1
    return n


def get_repo(src: str, work: Path) -> Path:
    if os.path.isdir(src):
        return Path(src)
    url = src if src.endswith(".git") else src.rstrip("/") + ".git"
    dest = work / re.sub(r"\W+", "_", src.split("github.com/")[-1])
    if not dest.exists():
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", url, str(dest)], check=True)
    return dest


def extract(src: str, work: Path) -> dict:
    root = get_repo(src, work)
    classes = {c: {"files": 0, "tokens": 0} for c in ("code", "docs", "content", "ci", "context", "other")}
    ctx_files, wf_files = [], []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = Path(dp) / fn
            rel = p.relative_to(root).as_posix()
            if fn in LOCKFILES or fn.endswith((".min.js", ".map")) or not is_text(p):
                continue
            c = classify(rel, p)
            classes[c]["files"] += 1
            classes[c]["tokens"] += tokens(p)
            if c == "context":
                ctx_files.append(rel)
            if c == "ci" and p.suffix in (".yml", ".yaml"):
                wf_files.append(p)

    head = sh(["git", "rev-parse", "HEAD"], root)
    context = []
    for rel in sorted(ctx_files):
        p = root / rel
        info = parse_context(p, root)
        last = sh(["git", "log", "-1", "--format=%H", "--", rel], root)
        behind = 0
        if last:
            scope = os.path.dirname(rel) or "."  # nested file: only its own subtree
            behind = int(sh(["git", "rev-list", "--count", f"{last}..HEAD", "--", scope,
                             ":(exclude)*.md", ":(exclude)*.mdx"], root) or 0)
        context.append({"path": rel, "tokens": tokens(p), "root": "/" not in rel or rel in CONTEXT_PATHS,
                        "last_commit": last[:10], "commits_behind": behind, **info})

    load = {}
    for c in context:
        if c["root"]:
            load[c["path"]] = c["tokens"]
            for r in c["imports"] + c["mandatory"]:
                load[r] = tokens(root / r)
    readme = next((root / f for f in os.listdir(root) if f.lower().startswith("readme")), None)
    readme_tokens = tokens(readme) if readme else 0

    digest = {
        "repo": src, "sha": head[:12],
        "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "classes": classes, "context": context,
        "load": {"tokens": sum(load.values()),
                 "files": [{"path": k, "tokens": v} for k, v in sorted(load.items(), key=lambda x: -x[1])]},
        "readme_tokens": readme_tokens,
        "ci": {"workflows": len(wf_files), "jobs": sum(ci_jobs(p) for p in wf_files)},
        "contributors_12m": len(sh(["git", "shortlog", "-sne", "--since=12 months ago", "HEAD"], root).splitlines()),
    }
    digest["risks"] = risks(digest)
    return digest


def risks(d: dict) -> list:
    out, lt = [], d["load"]["tokens"]
    if lt > ORIENT_MED:
        top = d["load"]["files"][0]
        out.append({"id": "R-ORIENT", "severity": "high" if lt > ORIENT_HIGH else "medium",
                    "at": top["path"], "note": f"Startup load {lt//1000}k tokens; largest: {top['path']} {top['tokens']//1000}k."})
    for c in d["context"]:
        if c["broken"]:
            out.append({"id": "R-BROKEN", "severity": "high" if len(c["broken"]) >= 3 else "medium",
                        "at": c["path"], "note": f"{len(c['broken'])} missing path(s): " + ", ".join(c["broken"][:3])})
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", default="digests")
    ap.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "shape-of-repos-cache"))
    a = ap.parse_args()
    Path(a.work).mkdir(parents=True, exist_ok=True)
    d = extract(a.src, Path(a.work))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    src = a.src if "github.com/" in a.src else Path(a.src).resolve().name
    name = re.sub(r"\W+", "_", src.split("github.com/")[-1].rstrip("/")).strip("_")
    f = Path(a.out) / f"{name}@{d['sha']}.json"
    f.write_text(json.dumps(d, indent=1))
    print(f, f"load={d['load']['tokens']}", [r["id"] for r in d["risks"]])
