"""Validate a course folder and print simulator truth tables for human review.

    python tools/validate_content.py content/sample
    python tools/validate_content.py content/sample --truth-table lac
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

CARD_FIELDS = {"id", "group", "source", "title", "question", "chain", "answer", "trap", "check"}


def matches(when: dict, state: dict) -> bool:
    return all(state.get(k) in v if isinstance(v, list) else state.get(k) == v for k, v in (when or {}).items())


def evaluate(spec: dict, inputs: dict) -> tuple[dict, dict]:
    """Python mirror of app/static/simulator.js evaluate(): first matching rule wins, in declaration order."""
    state, detail = dict(inputs), {}
    for var in spec["variables"]:
        rule = next((r for r in var["rules"] if matches(r.get("when"), state)), None)
        if rule is None:
            raise ValueError(f"{spec['id']}: no rule decides {var['id']!r} for {state}")
        state[var["id"]] = rule["key"]
        detail[var["id"]] = rule
    return state, detail


def combos(spec: dict):
    ids = [i["id"] for i in spec["inputs"]]
    for values in itertools.product(*[[v["key"] for v in i["values"]] for i in spec["inputs"]]):
        yield dict(zip(ids, values))


def check_chain(rows, where, errors):
    if not isinstance(rows, list) or not rows:
        errors.append(f"{where}: chain must be a non-empty list")
        return
    for r in rows:
        steps = r.get("steps") or []
        if not steps or steps[-1][1] is not None:
            errors.append(f"{where}: each chain row needs steps and the last step's edge must be null")
        if any(len(s) != 2 for s in steps):
            errors.append(f"{where}: steps are [node, edgeLabelOrNull] pairs")


def validate_simulator(spec: dict, folder: Path, errors: list[str]) -> None:
    sid = spec.get("id", "?")
    outputs = [v for v in spec.get("variables", []) if v.get("output")]
    if len(outputs) != 1:
        errors.append(f"simulator {sid}: exactly one variable must have \"output\": true")
    known = {i["id"] for i in spec["inputs"]} | {v["id"] for v in spec["variables"]}
    for phase in spec.get("phases", []):
        for vid in phase:
            if vid not in known:
                errors.append(f"simulator {sid}: phase refers to unknown variable {vid!r}")
    for inputs in combos(spec):
        try:
            state, _ = evaluate(spec, inputs)
        except ValueError as e:
            errors.append(str(e))
            continue
        for arm in spec.get("arms", []):
            if not any(matches(r.get("when"), state) for r in arm["rules"]):
                errors.append(f"simulator {sid}: arm {arm['label']!r} has no rule for {inputs}")
    for key in ("svg", "css"):
        ref = (spec.get("scene") or {}).get(key)
        if ref and not (folder / ref).is_file():
            errors.append(f"simulator {sid}: scene {key} file {ref} not found")
    if (spec.get("scene") or {}).get("svg"):
        svg = (folder / spec["scene"]["svg"]).read_text(encoding="utf-8") if (folder / spec["scene"]["svg"]).is_file() else ""
        if "style=" in svg or "<style" in svg or "<script" in svg:
            errors.append(f"simulator {sid}: scene SVG must not contain inline style or script (blocked by the CSP)")


def validate(folder: Path) -> list[str]:
    errors: list[str] = []
    sprint = json.loads((folder / "sprint.json").read_text(encoding="utf-8"))
    sims = {}
    for path in sorted((folder / "simulators").glob("*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        sims[spec["id"]] = spec
        validate_simulator(spec, folder, errors)
    seen = set()
    for c in sprint.get("cards", []):
        where = f"card {c.get('id', '?')}"
        missing = CARD_FIELDS - c.keys()
        if missing:
            errors.append(f"{where}: missing {sorted(missing)}")
            continue
        if c["id"] in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(c["id"])
        check_chain(c["chain"], where, errors)
        k = c["check"]
        if not (isinstance(k.get("correct"), int) and 0 <= k["correct"] < len(k.get("options", [])) and len(k["options"]) >= 2):
            errors.append(f"{where}: check.correct must index one of at least two options")
        if c.get("simulator") and c["simulator"] not in sims:
            errors.append(f"{where}: unknown simulator {c['simulator']!r}")
        if c.get("table"):
            width = len(c["table"]["headers"])
            if any(len(r) != width for r in c["table"]["rows"]):
                errors.append(f"{where}: every table row needs {width} cells")
    return errors


def truth_table(folder: Path, sid: str) -> str:
    spec = json.loads((folder / "simulators" / f"{sid}.json").read_text(encoding="utf-8"))
    cols = [i["id"] for i in spec["inputs"]] + [v["id"] for v in spec["variables"]]
    lines = [" | ".join(cols), " | ".join("---" for _ in cols)]
    for inputs in combos(spec):
        state, detail = evaluate(spec, inputs)
        lines.append(" | ".join(str(detail[c]["label"]) if c in detail else inputs[c] for c in cols))
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--truth-table", metavar="SIMULATOR_ID")
    args = ap.parse_args()
    if args.truth_table:
        print(truth_table(args.folder, args.truth_table))
        sys.exit(0)
    problems = validate(args.folder)
    print("\n".join(problems) or "Content OK")
    sys.exit(1 if problems else 0)
