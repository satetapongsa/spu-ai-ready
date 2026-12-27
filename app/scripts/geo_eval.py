"""GEO visibility and content gap report.

  python scripts/geo_eval.py template               print one blank observation line per question (JSONL)
  python scripts/geo_eval.py report [obs.jsonl]     write docs-ready Markdown to stdout

report reads the observations people copied from AI apps (provider, model, date, mode, question_id, prompt, answer),
the figures the site publishes, the measured crawler/referral counts, and asks the site's own search each question
to find topics with no page. Needs the database (run inside the web or mcp container). Nothing is estimated.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from spu import geo  # noqa: E402

def template() -> None:
    for qid, lang, text, _topic in geo.QUESTIONS:
        print(json.dumps({"date": date.today().isoformat(), "provider": "", "model": "", "mode": "no_mcp",
                          "question_id": qid, "lang": lang, "prompt": text, "answer": ""}, ensure_ascii=False))


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                row = json.loads(line)
            except ValueError:
                print(f"skip line {n}: not JSON", file=sys.stderr)
                continue
            if row.get("answer", "").strip():
                rows.append(row)
    return rows


def run_report(obs_path: Path) -> str:
    from sqlalchemy import select

    from spu.db import session_scope
    from spu.models import AiAnswer

    with session_scope() as s:
        tuition, published = geo.figure_sets(s)
        gaps = geo.content_gaps(s)
        traffic = geo.traffic_summary(s, 30)
        # answers recorded on the admin page count the same as the ones in the file
        stored = [{"provider": a.provider, "mode": a.mode, "question_id": a.question_id, "answer": a.answer}
                  for a in s.scalars(select(AiAnswer).order_by(AiAnswer.id))]
    return geo.report(load(obs_path) + stored, tuition, gaps, traffic, published)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "template":
        template()
    elif cmd == "report":
        print(run_report(Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/docs/geo/observations.jsonl")))
    else:
        sys.exit(__doc__)
