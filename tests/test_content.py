import sqlite3
import json
from pathlib import Path

from tools.audit_content import audit as audit_content
from tools.audit_usage import audit as audit_usage
from tools.validate_content import combos, evaluate, validate

CONTENT = Path(__file__).resolve().parents[1] / "content" / "sample"


def spec(sid):
    return json.loads((CONTENT / "simulators" / f"{sid}.json").read_text())


def test_sample_content_is_valid():
    assert validate(CONTENT) == []


def test_lac_truth_table_matches_textbook_model():
    expected = {
        ("high", "high"): ("low", "empty", "empty", "weak", "low"),
        ("high", "low"): ("low", "empty", "laci", "blocked", "basal"),
        ("low", "high"): ("high", "bound", "empty", "strong", "high"),
        ("low", "low"): ("high", "bound", "laci", "blocked", "basal"),
    }
    for inputs in combos(spec("lac")):
        state, _ = evaluate(spec("lac"), inputs)
        got = (state["cAMP"], state["capSite"], state["operator"], state["promoter"], state["transcription"])
        assert got == expected[(inputs["glucose"], inputs["lactose"])], inputs


def test_market_two_shocks_make_quantity_ambiguous():
    state, _ = evaluate(spec("market"), {"demand": "rises", "supply": "falls"})
    assert (state["price"], state["quantity"]) == ("up-strong", "ambiguous")


def test_validator_catches_an_undecided_state(tmp_path):
    bad = spec("lac")
    bad["variables"][0]["rules"].pop()  # glucose=low no longer decides cAMP
    (tmp_path / "simulators").mkdir()
    (tmp_path / "simulators" / "lac.json").write_text(json.dumps({**bad, "scene": {}}))
    (tmp_path / "sprint.json").write_text(json.dumps({"cards": []}))
    assert any("no rule decides 'cAMP'" in e for e in validate(tmp_path))


def test_sample_cards_pass_the_load_audit():
    assert [r for r in audit_content(CONTENT) if r["flags"]] == []


def test_usage_audit_flags_stalls_and_loops(tmp_path):
    db = sqlite3.connect(tmp_path / "p.sqlite3")
    db.executescript("CREATE TABLE progress(key TEXT PRIMARY KEY, value TEXT, revision INTEGER, updated REAL);"
                     "CREATE TABLE events(id INTEGER PRIMARY KEY, type TEXT, item TEXT, data TEXT, time REAL);")
    cards = {"lac-operon": {"opened": True, "checked": True, "checkCorrect": False},
             "controls": {"opened": True, "written": True, "got": 1, "of": 4}}
    db.execute("INSERT INTO progress VALUES('sprint', ?, 1, 0)", (json.dumps({"cards": cards}),))
    db.executemany("INSERT INTO events(type,item,data,time) VALUES('card-open','lac-operon','{}',?)", [(t,) for t in (0, 20, 40)])
    db.commit()
    report = audit_usage(tmp_path / "p.sqlite3", CONTENT)
    assert report["neverOpened"] == ["mismatch-repair", "market-shock"]
    assert report["stalledAfterCheck"] == ["lac-operon"]
    assert report["lowSelfMarks"] == ["controls (1/4)"]
    assert report["missedChecks"] == ["lac-operon"]
    assert report["reopenLoops"] == ["lac-operon"]
