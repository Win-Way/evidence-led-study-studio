"""Read-only usage audit: where is the learner actually getting stuck?

    python tools/audit_usage.py data/progress.sqlite3 content/sample

Signals reported (each is a prompt for a conversation, not a diagnosis):
  * never opened        cards with no open event
  * stalled after check opened or checked, never written from memory
  * low self-marks      written with under 60% of points ticked
  * re-open loops       the same card opened 3+ times within 2 minutes (often disorientation)
  * missed checks       one-link checks answered wrongly
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path


def audit(db_path: Path, content: Path) -> dict:
    cards = [c["id"] for c in json.loads((content / "sprint.json").read_text(encoding="utf-8"))["cards"]]
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    events = db.execute("SELECT type, item, data, time FROM events ORDER BY time").fetchall()
    row = db.execute("SELECT value FROM progress WHERE key='sprint'").fetchone()
    progress = json.loads(row[0])["cards"] if row else {}
    opens = defaultdict(list)
    for typ, item, _, t in events:
        if typ == "card-open":
            opens[item].append(t)
    loops = [c for c, ts in opens.items() if any(ts[i + 2] - ts[i] <= 120 for i in range(len(ts) - 2))]
    return {
        "cards": len(cards),
        "neverOpened": [c for c in cards if not progress.get(c, {}).get("opened")],
        "stalledAfterCheck": [c for c in cards if progress.get(c, {}).get("opened") and not progress[c].get("written")],
        "lowSelfMarks": [f"{c} ({p['got']}/{p['of']})" for c, p in progress.items() if p.get("written") and p["got"] < 0.6 * p["of"]],
        "missedChecks": [c for c, p in progress.items() if p.get("checked") and not p.get("checkCorrect")],
        "reopenLoops": loops,
        "activeDays": len({int(t // 86400) for *_, t in events}),
        "events": len(events),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print(json.dumps(audit(Path(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else "content/sample")), indent=2))
