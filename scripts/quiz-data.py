#!/usr/bin/env python3
"""Writes web/edge/quiz-data.json: what the edge worker needs to score the find-my-faculty quiz (web/edge/quiz.ts)
while the backend is down. The questions, weights and program profiles all come from app/spu, so the Python code
stays the only place they are edited. Run after scripts/snapshot-seo.mjs, or after changing the quiz:

    python scripts/quiz-data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from spu import assessment as quiz  # noqa: E402
from spu import match  # noqa: E402
from spu import skills  # noqa: E402

home = json.loads((ROOT / "web/public/_snapshot/pages/api/home.json").read_text(encoding="utf-8"))["data"]
programs = []
for faculty in home["faculties"]:
    for p in faculty["programs"]:
        info = quiz.ProgramInfo(p["id"], p["slug"], p["name_th"], p["faculty"], faculty["slug"], p["skills"],
                                p["is_open"])
        programs.append({"id": info.id, "slug": info.slug, "name_th": info.name_th, "faculty": info.faculty,
                         "is_open": info.is_open, "profile": quiz.program_profile(info),
                         "needs": skills.program_needs(info)})

data = {
    "questions": match.questions(),
    "interests": [[key, quiz.INTERESTS[key][0]] for key in quiz.I],
    "domains": list(quiz.D),
    "interest_domain": quiz.INTEREST_DOMAIN,
    "vibe": {qid: {oid: w for oid, _, w in opts} for qid, _, opts in match._VIBES.values()},
    "keys": {qid: [skill, right] for qid, skill, _, _, right in match._CHALLENGES.values()},
    "skills": {key: list(value) for key, value in skills.SKILLS.items()},
    "types": match.TYPES,
    "programs": programs,
}
out = ROOT / "web/edge/quiz-data.json"
out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
print(f"quiz data: {len(data['questions']['questions'])} questions, {len(programs)} programs -> {out.relative_to(ROOT)}")
