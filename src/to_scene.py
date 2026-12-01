#!/usr/bin/env python3
"""digest.json -> TSC scene JSON (Shape of Shapes format). Rules: SPEC.md §5.

Usage: python src/to_scene.py digests/<file>.json [--out scenes/]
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
    load = {f["path"]: f["tokens"] for f in d["load"]["files"]}
    nested = [c for c in d["context"] if not c["root"]]
    truth = [(p, t, False) for p, t in load.items()]
    truth += [(c["path"], c["tokens"], True) for c in nested[:MAX_NESTED]]
    rest = nested[MAX_NESTED:]
    if rest:
        truth.append((f"+{len(rest)} nested context", sum(c["tokens"] for c in rest), True))
    docs_t = d["classes"]["docs"]["tokens"]
    sized = [t for _, t, _ in truth] + [docs_t, d["classes"]["code"]["tokens"], d["classes"]["content"]["tokens"]]
    tmax = max(sized + [1])
    size = lambda t: round(0.3 + 0.7 * math.sqrt(t / tmax), 2)
    ids = {}

    # TRUTH band: load files first (by size), then nested, then docs aggregate. u spreads 0..9.
    row = truth + [("docs", docs_t, True)]
    step = 9 / max(len(row) - 1, 1)
    for i, (p, t, dashed) in enumerate(row):
        nid = f"t{i}"
        ids[p] = nid
        nodes.append({"id": nid, "u": round(i * step, 2), "v": round(BAND["TRUTH"] + (0.8 if i % 2 else 0), 2),
                      "size": size(t), "label": f"{short(p)} · {k(t)}", "labelSize": 1.2})
        lt = d["load"]["tokens"] or 1
        a = {"from": nid, "to": "agent"}
        if dashed:
            a["dashed"] = True
        else:
            a["weight"] = round(min(1 + 2 * t / lt, 2.4), 2)
        arrows.append(a)

    # BUILD band
    ct = d["classes"]["code"]["tokens"]
    nodes.append({"id": "code", "u": 6.0, "v": BAND["BUILD"], "size": size(ct), "label": f"code · {k(ct)}", "labelSize": 1.2})
    arrows.append({"from": "agent", "to": "code", "label": "edits"})
    if d["ci"]["jobs"]:
        clusters.append({"id": "ci", "u": 8.6, "v": BAND["BUILD"] + 0.6, "r": 0.6, "items": min(d["ci"]["jobs"], 24)})
        arrows.append({"from": "code", "to": "ci"})

    # DATA band
    nt = d["classes"]["content"]["tokens"]
    if nt:
        nodes.append({"id": "content", "u": 6.8, "v": BAND["DATA"], "size": size(nt), "label": f"content/data · {k(nt)}", "labelSize": 1.2})
        arrows.append({"from": "content", "to": "ci" if d["ci"]["jobs"] else "code", "dashed": True})

    actors = [{"id": "agent", "u": 2.8, "v": 4.6, "heading": 135, "role": "actor", "size": 1, "label": "coding agent", "labelSize": 1.2},
              {"id": "maint", "u": 0.4, "v": 5.6, "heading": 135, "role": "facilitator", "size": 1, "label": "maintainer", "labelSize": 1.2}]
    arrows.append({"from": "maint", "to": "agent", "bend": 0.3})
    n = d["contributors_12m"]
    if n > 1:
        teams.append({"id": "contrib", "u": 0.4, "v": 7.6, "heading": 135, "size": 0.5, "members": min(n, 6), "label": f"{n} contributors · 12 mo"})

    for i, r in enumerate(d["risks"]):
        nid = ids.get(r["at"])
        node = next((x for x in nodes if x["id"] == nid), None)
        u, v = (node["u"], node["v"]) if node else (2.8, 4.6)
        risks.append({"id": f"R{i+1}", "u": u, "v": v, "w": 1.3, "d": 1.3, "severity": r["severity"],
                      "label": r["id"], "note": r["note"]})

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
