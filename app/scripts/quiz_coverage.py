"""How well the 11-question quiz reaches every faculty: tries every answer to the 5 "what you like" questions
(6^5 = 7,776 sets) with random answers to the 6 skill questions, and counts how often each faculty comes out
first and in the top 3. Run it after changing weights in match.py or assessment.py.

    docker compose run --rm web python scripts/quiz_coverage.py          # programs in the local database
    docker compose run --rm web python scripts/quiz_coverage.py --live   # real catalogue from spu.ac.th

--live reads spu.ac.th inside a transaction that is rolled back: the database is never changed.
"""
from __future__ import annotations

import argparse
import collections
import itertools
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # run as a plain script from app/

from spu import match, services, spu_sync
from spu.db import SessionLocal


def programs(live: bool) -> list:
    s = SessionLocal()
    try:
        if live:
            spu_sync.sync(s)
            s.flush()
        return [p for p in services.program_infos(s) if p.is_open]
    finally:
        s.rollback()
        s.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="use the real catalogue from spu.ac.th (not saved)")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    progs = programs(args.live)
    qs = match.questions()["questions"]
    vibe = [q for q in qs if q["part"] == "vibe"]
    skills = [q for q in qs if q["part"] != "vibe"]
    rnd = random.Random(args.seed)
    first, top3, prog_first = collections.Counter(), collections.Counter(), collections.Counter()
    n = 0
    for combo in itertools.product(*[[o["id"] for o in q["options"]] for q in vibe]):
        picks = {q["id"]: o for q, o in zip(vibe, combo)}
        for q in skills:
            if rnd.random() < 0.8:  # about one skill question in five skipped
                picks[q["id"]] = rnd.choice(q["options"])["id"]
        top = match.evaluate({"picks": picks}, progs)["top"]
        n += 1
        first[top[0]["faculty"]] += 1
        prog_first[top[0]["name_th"]] += 1
        for f in top:
            top3[f["faculty"]] += 1
    faculties = sorted({p.faculty for p in progs}, key=lambda f: -top3[f])
    print(f"{n} answer sets, {len(progs)} programs, {len(faculties)} faculties")
    print(" first | top 3 | faculty")
    for f in faculties:
        print(f"{first[f] * 100 / n:5.1f}% | {top3[f] * 100 / n:5.1f}% | {f}")
    never = [p.name_th for p in progs if not prog_first[p.name_th]]
    print(f"programs never first: {len(never)} of {len(progs)}")
    for name in never:
        print(" -", name)


if __name__ == "__main__":
    main()
