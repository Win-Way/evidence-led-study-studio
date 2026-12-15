# The evidence-led workflow

This template came out of rebuilding a study app for one university student the night before a final. The first version looked complete: 30 units, maps, spaced review, timed mocks. The student still wasn't getting in. Diagnosing why produced a process that works for any course. This document describes it.

The core idea: **start from the marks a learner actually lost, not from the syllabus.** Then make every cause-and-effect relationship visible at once, and give the learner the answer before asking them to recall it.

---

## Phase 1 — Gather evidence (half a day)

Collect, in order of value:

| Source | What it tells you |
|---|---|
| Graded work **with the marking rubric** | Exactly which criterion lost each mark. This is the most valuable input. |
| The learner's own answer text | Whether the gap is missing knowledge, wrong level (function instead of structure), or broken organisation |
| Exam scope statements (syllabus, instructor remarks) | What is in and out of scope; question formats |
| Lecture transcripts | Explanations spoken but never written on slides; these gaps are often invisible from slides alone |
| The learner's description of where they struggle | Hypotheses to test, not conclusions |
| Usage logs, if an app already exists | Where they actually stop (see Phase 2) |

**Privacy:** learner work, grades and instructor materials stay in a private location (e.g. `content/private/`, which is git-ignored). Never commit them to a public repo.

## Phase 2 — Diagnose (two hours)

Build a **loss table**: one row per lost criterion.

| Assessment | Criterion lost | Marks | What the answer did instead | Gap type |
|---|---|---|---|---|
| Test A | Carry the input signal through to the binding site it controls | 3 | Named the signal, stopped before the DNA site | Broken chain |
| Test B | Compare the corresponding parts of two structures | 2 | Described what each one does instead | Wrong level |

Common gap types: *missing knowledge*, *broken chain* (knows each piece but not the link), *wrong level* (function vs structure vs evidence), *precision* (sign without magnitude), *experimental logic* (what a control rules out).

If an app already exists, run the two audits:

```bash
python tools/audit_content.py content/<course>   # load: words, caveat density, chain length
python tools/audit_usage.py data/progress.sqlite3 content/<course>   # stalls, loops, never-opened
```

Signals that mattered in the original diagnosis:

- **Coverage collapse:** a handful of units opened out of 30, and none from the weakest instructor's section.
- **Retrieval abandonment:** free-recall attempts started and left empty. Recall was being asked for before the learner could succeed.
- **Re-open loops:** the same page opened repeatedly within seconds. The learner was looking for something and not finding it.
- **Content overload:** ~120,000 words of teaching text, the same idea explained in 4–5 layers, and ~180 clickable controls on one lesson page.
- **Hedging:** about one caveat or negation every 40–50 words. Negated statements are slower to process and are often remembered without the "not".
- **Animations that moved, not explained:** shapes slid around, but the causal variables (the intermediate states) were never shown.

## Phase 3 — Design the cards

One card per loss-table row (or per instructor-flagged topic). Every card has the same three steps.

1. **Learn it (worked example first).** A cause → effect chain with every intermediate state as its own node. Then the full-mark answer written as the marker's points, and one line on where marks are lost.
2. **Check one link.** A single question about the link the learner missed, with options shuffled.
3. **Write it from memory.** Everything is hidden; the learner answers on paper, then ticks the points they actually wrote. Missed points are saved.

Writing rules (enforced by `audit_content.py`):

- State causes positively ("Operator: empty") rather than as negations ("LacI not bound").
- Under ~350 words per card; at most ~7 answer points; chain nodes under 12 words.
- Put scientific limits in one place, not woven through every sentence.
- Use a comparison table when the question asks you to *compare*; one row per thing compared.

## Phase 4 — Build simulators where relationships interact

Build a simulator when the answer depends on **several interacting variables**: if a learner must hold more than about three states in their head at once, put them on screen.

For each system:

1. List the inputs the learner can change (2–3, two values each, is plenty).
2. List the intermediate variables in causal order. **These are what the learner loses**; every one gets a row in the state table.
3. Write the rules. The first matching rule wins, in declaration order.
4. Write the causal arms (the chains shown beside the table) for each state.
5. Group variables into phases so the animation plays in causal order: signal → messenger → binding → output.
6. Optionally draw an SVG scene with `data-var` attributes; styling for each state lives in CSS.

Then **review the truth table against the rubric** before any learner sees it:

```bash
python tools/validate_content.py content/<course> --truth-table <simulator-id>
```

Pin the reviewed table in a test (see `tests/test_content.py`) so later edits can't silently break the science.

## Phase 5 — QA before release

- `python tools/validate_content.py content/<course>`: schema, every input combination decided, every arm covered, no inline style or script in scenes.
- `python tools/audit_content.py content/<course>`: load flags.
- `pytest`: server security plus pinned truth tables.
- Click through every card in a browser (desktop and phone width) using a **separate test data folder**, never the learner's.
- Deploy only after a preview build passes; keep the learner's data directory untouched.

## Phase 6 — Observe and revise

Re-run `audit_usage.py` after each study session. Act on what you see:

| Signal | Response |
|---|---|
| Card never opened | Move it up; make the title name the exact gap |
| Opened, never written | The check or write step is too hard: add a scaffold card first |
| Low self-mark on the same points twice | Those points need their own card or a simulator |
| Re-open loops | Navigation or naming problem, not a knowledge problem |

These are prompts for a conversation with the learner, not automatic diagnoses.
