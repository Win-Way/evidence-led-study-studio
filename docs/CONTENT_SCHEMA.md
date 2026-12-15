# Content schema

A course is a folder (default `content/sample`, or set `STUDIO_CONTENT`):

```
content/<course>/
  sprint.json              cards
  simulators/<id>.json     one file per simulator
  simulators/<id>.svg      optional scene
  simulators/<id>.css      optional scene styles
```

Content is trusted author material: scene SVG is inserted as markup. Never load learner-supplied files as content.

## sprint.json

```jsonc
{
  "title": "Exam sprint",
  "course": "Shown above the title",
  "intro": "One paragraph",
  "examDate": "2027-01-20T09:00:00-05:00",   // or null to hide the countdown
  "cards": [{
    "id": "unique-id",
    "group": "Section heading (cards are grouped in first-seen order)",
    "source": "Midterm · lost 3 of 5",      // where the gap came from
    "title": "Names the exact gap",
    "question": "Exam-style question",
    "simulator": "lac",                       // optional: id of a simulator
    "table": {"headers": [...], "rows": [[...]]},   // optional comparison table
    "chain": [{"label": "Arm name", "steps": [["Node", "edge label"], ["Last node", null]]}],
    "answer": ["Full-mark point", "..."],
    "trap": "Where marks are lost",
    "check": {"prompt": "...", "options": ["correct", "distractor", "..."], "correct": 0, "why": "..."}
  }]
}
```

`check.options` are shown in a stable shuffled order, so `correct` may stay `0` when authoring.

## simulators/&lt;id&gt;.json

```jsonc
{
  "id": "lac",
  "title": "Lac operon",
  "blurb": "One line for the feature button",
  "inputs": [{"id": "glucose", "label": "Glucose", "default": "high",
              "values": [{"key": "high", "label": "High"}, {"key": "low", "label": "Low"}]}],
  "variables": [                     // evaluated in order; rules may use inputs and earlier variables
    {"id": "cAMP", "label": "cAMP", "note": "optional small print",
     "rules": [{"when": {"glucose": "high"}, "key": "low", "label": "Low"},
               {"when": {"glucose": "low"},  "key": "high", "label": "High"}]},
    {"id": "transcription", "label": "Transcription", "output": true,    // exactly one output
     "rules": [{"when": {"operator": "laci"}, "key": "basal", "label": "Repressed (basal)", "level": 0.05}]}
  ],
  "arms": [{"label": "Activator arm",
            "rules": [{"when": {"glucose": "high"}, "steps": [["High glucose", "lowers"], ["cAMP low", null]]}]}],
  "phases": [["glucose"], ["cAMP"], ["transcription"]],
  "scene": {"svg": "simulators/lac.svg", "css": "simulators/lac.css"}    // optional
}
```

- `when` matches exact values; a list means "any of". `{}` matches everything (use as a final fallback).
- `level` (0–1) drives any scene element with `data-level="<variable id>"` (a horizontal meter).
- In **test mode** the learner predicts the output variable; choices are its rule labels.

## Scenes

Mark any SVG element with `data-var="<input or variable id>"`. The engine sets `data-value="<key>"` on it phase by phase, and your CSS does the rest:

```css
.lac g.cap[data-value="empty"] { transform: translate(0, -118px); opacity: .45; }
.lac .mover { transition: transform 1s; }
```

The server's Content-Security-Policy blocks inline `style` attributes and scripts, so keep all styling in the scene CSS file. `validate_content.py` checks this.
