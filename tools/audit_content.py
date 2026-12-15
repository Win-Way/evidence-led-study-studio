"""Cognitive-load audit for a course folder: is each card short, positive and concrete enough?

    python tools/audit_content.py content/sample

Flags, per card (thresholds are working heuristics, not research-derived cut-offs):
  * words   > 350      card is turning back into a reading assignment
  * caveat  > 1 per 60 words   hedges/negations crowd out the causal claim
  * answer  > 7 points  more than a marker is likely to want
  * chain node > 12 words, or a chain row > 6 nodes   no longer one glance
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CAVEAT = re.compile(r"\b(not|n't|cannot|never|only|may|might|avoid|schematic|qualitative|unverified|limitation)\b", re.I)


def words(text: str) -> int:
    return len(text.split())


def card_text(card: dict) -> str:
    parts = [card["question"], card["trap"], *card["answer"], card["check"]["prompt"], card["check"]["why"]]
    parts += [n for row in card["chain"] for n, e in row["steps"]] + [e or "" for row in card["chain"] for _, e in row["steps"]]
    if card.get("table"):
        parts += [c for row in card["table"]["rows"] for c in row]
    return " ".join(parts)


def audit(folder: Path) -> list[dict]:
    sprint = json.loads((folder / "sprint.json").read_text(encoding="utf-8"))
    report = []
    for c in sprint["cards"]:
        text = card_text(c)
        w, cav = words(text), len(CAVEAT.findall(text))
        flags = []
        if w > 350:
            flags.append(f"{w} words")
        if cav and w / cav < 60:
            flags.append(f"caveat every {w // cav} words")
        if len(c["answer"]) > 7:
            flags.append(f"{len(c['answer'])} answer points")
        long_nodes = [n for row in c["chain"] for n, _ in row["steps"] if words(n) > 12]
        if long_nodes:
            flags.append(f"{len(long_nodes)} chain node(s) over 12 words")
        if any(len(row["steps"]) > 6 for row in c["chain"]):
            flags.append("chain row over 6 nodes")
        report.append({"card": c["id"], "words": w, "caveats": cav, "answerPoints": len(c["answer"]), "flags": flags})
    return report


if __name__ == "__main__":
    rows = audit(Path(sys.argv[1] if len(sys.argv) > 1 else "content/sample"))
    width = max(len(r["card"]) for r in rows)
    for r in rows:
        print(f"{r['card']:<{width}}  {r['words']:>4} words  {r['caveats']:>2} caveats  {r['answerPoints']} points  {'; '.join(r['flags']) or 'ok'}")
    sys.exit(1 if any(r["flags"] for r in rows) else 0)
