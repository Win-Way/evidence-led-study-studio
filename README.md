# Evidence-led study studio

A small, local-first study app and a repeatable method for building one around **the marks a learner actually lost**.

Most study apps start from the syllabus. This one starts from graded work: each lost rubric criterion becomes one card, and each system with interacting parts becomes a simulator that keeps every intermediate state on screen.

- **Sprint cards** — see the cause → effect chain, read the full-mark answer, check one link, then write it from memory and self-mark against the marker's points.
- **Causal simulators** — flip inputs and watch the intermediate variables change *in causal order*, with a live state table and an optional animated SVG scene. "Test me" mode makes the learner predict first.
- **Audit tools** — measure content load (words, caveat density, chain length) and usage signals (never opened, stalled, re-open loops) so the next revision is driven by evidence.

The method is in **[docs/WORKFLOW.md](docs/WORKFLOW.md)**. The content format is in **[docs/CONTENT_SCHEMA.md](docs/CONTENT_SCHEMA.md)**.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.server                # http://127.0.0.1:8840, sample course, no password
```

Options (environment variables):

| Variable | Default | Purpose |
|---|---|---|
| `STUDIO_CONTENT` | `content/sample` | Course folder to serve |
| `STUDIO_DATA` | `data/` | Where `progress.sqlite3` is stored (git-ignored) |
| `STUDIO_PASSWORD` | *(empty)* | Require a password before any content or progress is served |
| `STUDIO_HOST` / `STUDIO_PORT` | `127.0.0.1` / `8840` | Bind address |

The sample course is deliberately mixed: a gene-regulation simulator with an animated scene, a supply-and-demand simulator with no scene at all, and two plain cards. The engine doesn't care about the subject.

## Make your own course

1. Copy `content/sample` to `content/<course>` (or keep it outside the repo; see Privacy).
2. Write one card per lost criterion, following [the workflow](docs/WORKFLOW.md).
3. Add simulators for any topic where three or more states interact.
4. Check and review:

   ```bash
   python tools/validate_content.py content/<course>
   python tools/validate_content.py content/<course> --truth-table <simulator-id>
   python tools/audit_content.py content/<course>
   ```

5. Run it with `STUDIO_CONTENT=content/<course> python -m app.server`.
6. After study sessions: `python tools/audit_usage.py data/progress.sqlite3 content/<course>`.

## Layout

```
app/server.py            FastAPI: content, progress (SQLite, revisioned), events, optional password, strict CSP
app/static/              No-build front end: sprint.js (cards), simulator.js (engine), ui.js, studio.css
content/sample/          Sample course: sprint.json + simulators/
tools/                   validate_content.py, audit_content.py, audit_usage.py
tests/                   Server security, pinned truth tables, audits
```

## Privacy

Learner work, grades, usage data and instructor materials are personal or copyrighted. Keep them out of this repository: `data/` and `content/private/` are git-ignored. Exposing a local instance to the internet (e.g. through a tunnel) should always use `STUDIO_PASSWORD` and HTTPS.

## Status

Small and deliberately plain: one learner per instance, self-marking (no automatic grading), no accounts. The simulators are qualitative teaching models, not quantitative ones.

## License

MIT; see [LICENSE](LICENSE).
