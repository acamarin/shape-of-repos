#!/usr/bin/env python3
"""digest.json -> TSC scene JSON (Shape of Shapes format + `meta` for the app). Rules: SPEC.md §5.

Usage: python src/to_scene.py <digest.json> [--out scenes/]
"""
import argparse, json, math, re
from pathlib import Path

BAND = {"TRUTH": 1.6, "BUILD": 5.0, "DATA": 8.4}
MAX_NESTED = 4


def k(t):
    return "<1k" if t < 1000 else f"{round(t / 1000)}k"


def short(path):
    return path.split("/")[-1] if path.count("/") < 2 else "…/" + "/".join(path.split("/")[-2:])


def scene(d):
    nodes, arrows, risks, clusters, teams = [], [], [], [], []
    lt = d["load"]["tokens"] or 1
    ctx = {c["path"]: c for c in d["context"]}
    nested = [c for c in d["context"] if not c["root"]]

    # TRUTH band rows: (path, tokens, kind). kind: load | referenced | nested | aggregate
    truth = [(f["path"], f["tokens"], "load") for f in d["load"]["files"]]
    truth += [(f["path"], f["tokens"], "referenced") for f in d.get("referenced", [])]
    truth += [(c["path"], c["tokens"], "nested") for c in nested[:MAX_NESTED]]
    rest = nested[MAX_NESTED:]
    if rest:
        truth.append((f"+{len(rest)} nested context", sum(c["tokens"] for c in rest), "nested"))
    truth.append(("other docs", d["classes"]["docs"]["tokens"], "aggregate"))

    sizes = [t for _, t, _ in truth] + [d["classes"]["code"]["tokens"], d["classes"]["content"]["tokens"]]
    tmax = max(sizes + [1])
    size = lambda t: round(0.3 + 0.7 * math.sqrt(t / tmax), 2)
    ids = {}
    step = 9 / max(len(truth) - 1, 1)
    for i, (p, t, kind) in enumerate(truth):
        nid = f"t{i}"
        ids[p] = nid
        c = ctx.get(p, {})
        meta = {"kind": kind, "path": p, "tokens": t,
                "share": round(t / lt, 3) if kind == "load" else None,
                "role": {"load": "Read at the start of every session",
                         "referenced": "Linked from the instructions; read when a task needs it",
                         "nested": "Instructions for one folder; read when working there",
                         "aggregate": "All other documentation, read on demand"}[kind]}
        if c:
            meta.update({"refs": len(c["refs"]), "broken": c["broken"], "commits_behind": c["commits_behind"],
                         "last_commit": c["last_commit"], "imports": c["imports"], "mandatory": c["mandatory"]})
        nodes.append({"id": nid, "u": round(i * step, 2), "v": round(BAND["TRUTH"] + (0.8 if i % 2 else 0), 2),
                      "size": size(t), "label": f"{short(p)} · {k(t)}", "labelSize": 1.2, "meta": meta})
        a = {"from": nid, "to": "agent"}
        if kind == "load":
            a["weight"] = round(min(1 + 2 * t / lt, 2.4), 2)
        else:
            a["dashed"] = True
        arrows.append(a)

    ct = d["classes"]["code"]["tokens"]
    nodes.append({"id": "code", "u": 6.0, "v": BAND["BUILD"], "size": size(ct), "label": f"code · {k(ct)}",
                  "labelSize": 1.2, "meta": {"kind": "code", "tokens": ct, "files": d["classes"]["code"]["files"],
                                             "role": "Source code. Agents read parts of it, task by task"}})
    arrows.append({"from": "agent", "to": "code", "label": "edits"})
    if d["ci"]["jobs"]:
        clusters.append({"id": "ci", "u": 8.6, "v": BAND["BUILD"] + 0.6, "r": 0.6, "items": min(d["ci"]["jobs"], 24),
                         "meta": {"kind": "ci", "jobs": d["ci"]["jobs"], "workflows": d["ci"]["workflows"],
                                  "role": "Automated checks that run on each change"}})
        arrows.append({"from": "code", "to": "ci"})
    nt = d["classes"]["content"]["tokens"]
    if nt:
        nodes.append({"id": "content", "u": 6.8, "v": BAND["DATA"], "size": size(nt), "label": f"content/data · {k(nt)}",
                      "labelSize": 1.2, "meta": {"kind": "content", "tokens": nt, "files": d["classes"]["content"]["files"],
                                                 "role": "Content and data files"}})
        arrows.append({"from": "content", "to": "ci" if d["ci"]["jobs"] else "code", "dashed": True})

    actors = [{"id": "agent", "u": 2.8, "v": 4.6, "heading": 135, "role": "actor", "size": 1, "label": "coding agent",
               "labelSize": 1.2, "meta": {"kind": "agent", "tokens": d["load"]["tokens"],
                                          "role": "Reads the startup load before each session, then works"}},
              {"id": "maint", "u": 0.4, "v": 5.6, "heading": 135, "role": "facilitator", "size": 1, "label": "maintainer",
               "labelSize": 1.2, "meta": {"kind": "maintainer", "role": "Writes the instructions the agent follows"}}]
    arrows.append({"from": "maint", "to": "agent", "bend": 0.3})
    n = d["contributors_12m"]
    if n > 1:
        teams.append({"id": "contrib", "u": 0.4, "v": 7.6, "heading": 135, "size": 0.5, "members": min(n, 6),
                      "label": f"{n} contributors · 12 mo", "meta": {"kind": "team", "count": n,
                                                                     "role": "People who changed the repo in the last 12 months"}})

    for i, r in enumerate(d["risks"]):
        node = next((x for x in nodes if x["id"] == ids.get(r["at"])), None)
        u, v = (node["u"], node["v"]) if node else (2.8, 4.6)
        risks.append({"id": f"R{i+1}", "u": u, "v": v, "w": 1.3, "d": 1.3, "severity": r["severity"],
                      "label": r["id"], "note": r["note"], "meta": {"kind": "risk", "rule": r["id"], "at": r["at"]}})

    title = "The shape of the repo · " + re.sub(r"^https?://github.com/", "", d["repo"]).rstrip("/")
    return {"title": f"{title} @ {d['sha'][:7]}", "mode": "single", "display": "glyph",
            "nodes": nodes, "actors": actors, "teams": teams, "clusters": clusters, "arrows": arrows,
            "risks": risks, "notes": [{"u": 9.4, "v": 0.2, "text": f"startup load {k(d['load']['tokens'])} tokens", "size": 0.3}],
            "insets": []}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("digest")
    ap.add_argument("--out", default="scenes")
    a = ap.parse_args()
    d = json.loads(Path(a.digest).read_text())
    s = scene(d)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    f = Path(a.out) / Path(a.digest).name
    f.write_text(json.dumps(s, indent=1))
    print(f, len(s["nodes"]), "nodes", len(s["risks"]), "risks")
