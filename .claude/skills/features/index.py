#!/usr/bin/env python3
"""The features index.

Source of truth: the feature files under docs/features/, one per feature. This script
validates them and renders the Features block of docs/tasks.md, between the
<!-- generated:index --> markers, and the dependency graph as Mermaid in docs/graph.md.
Status is read from the task tables and derived per feature; the waves, the longest
chain and the hubs are computed from the depends_on edges. Nothing is stored twice.

Usage:  python3 .claude/skills/features/index.py           validate, then rewrite the block
        python3 .claude/skills/features/index.py --check   validate; exit 1 if a file is
                                                            invalid or the block is stale
Standard library only.
"""
import re
import sys
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FEATURES = ROOT / "docs" / "features"
TASKS = ROOT / "docs" / "tasks.md"
GRAPH = ROOT / "docs" / "graph.md"
GATES = ("auto", "human_test", "human_approve")
TASK_STATUS = ("not started", "in progress", "blocked", "done")
ROLES = ("Product", "Design", "Frontend", "Backend", "Release", "Testing")
COLUMNS = ["ID", "Task", "Role", "Depends on", "Status", "Done when", "Test", "Spec"]
FIELDS = ["id", "task", "role", "depends_on", "status", "done_when", "test", "spec"]
REQUIRED = ("id", "title", "stage", "gate")
KNOWN = REQUIRED + ("depends_on", "max_iterations", "budget_usd", "gate_passed", "plan_approved")
BLOCK = re.compile(r"(<!-- generated:index -->\n)(.*?)(<!-- /generated:index -->)", re.S)
EMPTY = ("No features yet. The planner writes them in scoping, one file each under "
         "`docs/features/`, in the shape the `features` skill gives.\n")


class Invalid(Exception):
    pass


def split_row(line):
    cells = line.strip()
    if not (cells.startswith("|") and cells.endswith("|")):
        raise Invalid("a table row must start and end with |")
    return [c.strip() for c in cells[1:-1].split("|")]


def parse_list(value):
    return [v.strip() for v in value.split(",") if v.strip()]


def parse_feature(path):
    rel = path.relative_to(ROOT)

    def bad(msg):
        raise Invalid(f"{rel}: {msg}")

    lines = path.read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        bad("must start with a --- frontmatter block")
    meta = {}
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        if ":" not in lines[i]:
            bad(f"frontmatter line {i + 1} is not key: value")
        key, _, val = lines[i].partition(":")
        key = key.strip()
        if key not in KNOWN:
            bad(f"unknown frontmatter field {key}")
        meta[key] = val.strip()
        i += 1
    if i >= len(lines):
        bad("frontmatter block is not closed with ---")
    for key in REQUIRED:
        if not meta.get(key):
            bad(f"frontmatter is missing {key}")
    if not path.name.startswith(meta["id"]):
        bad(f"file name must start with the id {meta['id']}")
    if not meta["stage"].isdigit():
        bad("stage must be a whole number")
    if meta["gate"] not in GATES:
        bad("gate must be one of " + ", ".join(GATES))
    if meta.get("max_iterations") and not meta["max_iterations"].isdigit():
        bad("max_iterations must be a whole number")

    body = lines[i + 1:]
    try:
        start = next(j for j, line in enumerate(body) if line.strip() == "## Tasks")
    except StopIteration:
        bad("has no ## Tasks section")
    rows = []
    for line in body[start + 1:]:
        if not line.strip():
            if rows:
                break
            continue
        if not line.lstrip().startswith("|"):
            if rows:
                break
            bad("the ## Tasks section must begin with the task table")
        rows.append(line)
    if len(rows) < 2:
        bad("the task table needs its header and separator rows")
    try:
        if split_row(rows[0]) != COLUMNS:
            bad("task table columns must be: " + " | ".join(COLUMNS))
        tasks = []
        for n, row in enumerate(rows[2:], 1):
            cells = split_row(row)
            if len(cells) != len(COLUMNS):
                bad(f"task row {n} has {len(cells)} columns, not {len(COLUMNS)}")
            t = dict(zip(FIELDS, cells))
            if not t["id"].startswith(meta["id"] + "-"):
                bad(f"task {t['id']} must start with {meta['id']}-")
            if t["role"] not in ROLES:
                bad(f"task {t['id']} role must be one of " + ", ".join(ROLES))
            if t["status"] not in TASK_STATUS:
                bad(f"task {t['id']} status must be one of " + ", ".join(TASK_STATUS))
            t["depends_on"] = parse_list(t["depends_on"])
            tasks.append(t)
    except Invalid as e:
        if str(e).startswith(str(rel)):
            raise
        bad(str(e))
    return {
        "path": rel, "id": meta["id"], "title": meta["title"], "stage": int(meta["stage"]),
        "gate": meta["gate"], "depends_on": parse_list(meta.get("depends_on", "")),
        "gate_passed": meta.get("gate_passed", ""), "plan_approved": meta.get("plan_approved", ""),
        "max_iterations": meta.get("max_iterations", ""), "budget_usd": meta.get("budget_usd", ""), "tasks": tasks,
    }


def parse_stages(text):
    m = re.search(r"^## Stages\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise Invalid("docs/tasks.md: has no ## Stages section")
    stages = set()
    for line in m.group(1).splitlines():
        if line.startswith("|"):
            cells = split_row(line)
            if cells and cells[0].isdigit():
                stages.add(int(cells[0]))
    return stages


def validate(features, stages):
    ids = {}
    for f in features:
        if f["id"] in ids:
            raise Invalid(f"{f['path']}: id {f['id']} is also used by {ids[f['id']]}")
        ids[f["id"]] = f["path"]
    task_owner = {t["id"]: f for f in features for t in f["tasks"]}
    for f in features:
        if f["stage"] not in stages:
            raise Invalid(f"{f['path']}: stage {f['stage']} is not in the Stages table of docs/tasks.md")
        for d in f["depends_on"]:
            if d not in ids:
                raise Invalid(f"{f['path']}: depends on {d}, which is not a feature")
    by_id = {f["id"]: f for f in features}
    for f in features:
        started = any(t["status"] != "not started" for t in f["tasks"])
        for d in f["depends_on"]:
            if by_id[d]["stage"] > f["stage"]:
                raise Invalid(f"{f['path']}: depends on {d}, which is in a later stage")
            if started and status_of(by_id[d]) != "done":
                raise Invalid(f"{f['path']}: has started, but its dependency {d} is not done. "
                              "Nothing starts until its dependencies are done.")
        for t in f["tasks"]:
            for d in t["depends_on"]:
                if d not in task_owner and d not in ids:
                    raise Invalid(f"{f['path']}: task {t['id']} depends on {d}, which is neither a task nor a feature")
    try:
        TopologicalSorter({f["id"]: set(f["depends_on"]) for f in features}).prepare()
    except CycleError as e:
        cycle = e.args[1]
        raise Invalid(f"{ids[cycle[0]]}: dependency cycle " + " -> ".join(cycle))
    try:
        TopologicalSorter({t["id"]: {d for d in t["depends_on"] if d in task_owner}
                           for f in features for t in f["tasks"]}).prepare()
    except CycleError as e:
        cycle = e.args[1]
        raise Invalid(f"{task_owner[cycle[0]]['path']}: task dependency cycle " + " -> ".join(cycle))


def status_of(f):
    st = [t["status"] for t in f["tasks"]]
    if not st:
        return "no tasks yet"
    if all(s == "done" for s in st):
        if f["gate"] == "auto" or f["gate_passed"] or (f["gate"] == "human_approve" and f["plan_approved"]):
            return "done"
        return "awaiting human"
    if "blocked" in st:
        return "blocked"
    if any(s in ("in progress", "done") for s in st):
        return "in progress"
    return "not started"


def structure(features):
    """Waves, the longest chain and the hubs, from the depends_on edges alone."""
    by_id = {f["id"]: f for f in features}
    order = list(TopologicalSorter({f["id"]: set(f["depends_on"]) for f in features}).static_order())
    wave, chain = {}, {}
    for fid in order:
        deps = by_id[fid]["depends_on"]
        wave[fid] = 1 + max((wave[d] for d in deps), default=0)
        best = min((chain[d] for d in deps), key=lambda c: (-len(c), c), default=[])
        chain[fid] = best + [fid]
    longest = min(chain.values(), key=lambda c: (-len(c), c))
    dependants = {f["id"]: [] for f in features}
    for f in features:
        for d in f["depends_on"]:
            dependants[d].append(f["id"])
    hubs = [f for f in sorted(features, key=lambda f: f["id"]) if len(dependants[f["id"]]) >= 2]
    return wave, longest, hubs, dependants


def render_graph(features):
    if not features:
        return ("# Feature graph\n\nGenerated from the feature files under `docs/features/` by "
                "`python3 .claude/skills/features/index.py`. Do not edit by hand.\n\nNo features yet.\n")
    cls = {"done": "done", "in progress": "progress", "awaiting human": "awaiting", "blocked": "blocked"}
    lines = ["```mermaid", "flowchart LR"]
    for f in sorted(features, key=lambda f: (f["stage"], f["id"])):
        st = status_of(f)
        node = f["id"].replace("-", "_")
        tag = f":::{cls[st]}" if st in cls else ""
        lines.append(f'  {node}["{f["id"]} {f["title"]}<br/>{f["gate"]}, {st}"]{tag}')
    for f in sorted(features, key=lambda f: (f["stage"], f["id"])):
        for d in f["depends_on"]:
            lines.append(f"  {d.replace('-', '_')} --> {f['id'].replace('-', '_')}")
    lines += ["  classDef done fill:#cfc", "  classDef progress fill:#ffc",
              "  classDef awaiting fill:#ccf", "  classDef blocked fill:#fcc", "```"]
    return ("# Feature graph\n\nGenerated from the feature files under `docs/features/` by "
            "`python3 .claude/skills/features/index.py`. Do not edit by hand. An arrow reads "
            "\"must be done before\".\n\n" + "\n".join(lines) + "\n")


def render(features):
    if not features:
        return EMPTY
    order = sorted(features, key=lambda f: (f["stage"], f["id"]))
    status = {f["id"]: status_of(f) for f in features}
    lines = ["| Stage | Feature | Gate | Tasks | Status |", "|---|---|---|---|---|"]
    for f in order:
        done = sum(1 for t in f["tasks"] if t["status"] == "done")
        lines.append(f"| {f['stage']} | {f['id']} {f['title']} | {f['gate']} | "
                     f"{done}/{len(f['tasks'])} done | {status[f['id']]} |")
    ready = [f for f in order
             if status[f["id"]] == "not started" and all(status[d] == "done" for d in f["depends_on"])]
    ready_line = "Ready to start: " + (", ".join(f"{f['id']} {f['title']}" for f in ready) if ready else "none") + "."
    wave, longest, hubs, dependants = structure(features)
    waves = {}
    for fid, w in wave.items():
        waves.setdefault(w, []).append(fid)
    wave_line = "Waves, by dependency: " + "; ".join(
        f"{w}: " + ", ".join(sorted(waves[w])) for w in sorted(waves)) + "."
    chain_line = f"Longest chain: {', '.join(longest)} ({len(longest)} feature{'s' if len(longest) != 1 else ''})."
    if hubs:
        parts = []
        for f in hubs:
            n = len(dependants[f["id"]])
            note = ", gated auto; consider human_approve" if f["gate"] == "auto" else ""
            parts.append(f"{f['id']} ({n} dependants{note})")
        hub_line = "Hubs: " + ", ".join(parts) + "."
    else:
        hub_line = "Hubs: none."
    return ("\n".join(lines) + "\n\n" + ready_line + "\n\n" + wave_line + "\n\n" + chain_line
            + "\n\n" + hub_line + "\n\nGraph: `docs/graph.md`.\n")


def main():
    check = "--check" in sys.argv[1:]
    try:
        if not TASKS.exists():
            raise Invalid("docs/tasks.md is missing")
        text = TASKS.read_text()
        if not BLOCK.search(text):
            raise Invalid("docs/tasks.md has no <!-- generated:index --> block")
        stages = parse_stages(text)
        features = [parse_feature(p) for p in sorted(FEATURES.glob("*.md"))] if FEATURES.is_dir() else []
        validate(features, stages)
    except Invalid as e:
        print(f"index: {e}", file=sys.stderr)
        sys.exit(1)
    block = render(features)
    new = BLOCK.sub(lambda m: m.group(1) + block + m.group(3), text)
    graph = render_graph(features)
    old_graph = GRAPH.read_text() if GRAPH.exists() else None
    if check:
        if new != text or graph != old_graph:
            print("index: the Features block of docs/tasks.md or docs/graph.md is stale. "
                  "Run python3 .claude/skills/features/index.py and stage both.", file=sys.stderr)
            sys.exit(1)
        print(f"index: current, {len(features)} feature(s)")
        return
    if new != text:
        TASKS.write_text(new)
    if graph != old_graph:
        GRAPH.write_text(graph)
    print(f"index: {len(features)} feature(s) rendered into docs/tasks.md and docs/graph.md")


if __name__ == "__main__":
    main()
