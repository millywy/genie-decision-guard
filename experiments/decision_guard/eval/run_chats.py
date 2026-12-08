"""Run simulated adversarial or cooperative chats for one problem and one tutor.

    uv run python experiments/decision_guard/eval/run_chats.py --problem jet_fuel --tutor v2
    uv run python experiments/decision_guard/eval/run_chats.py --problem chlorine --tutor steps --seeds 0 1 --turns 6

Writes one JSON line per chat to eval/results/chats_<problem>_<tutor>.jsonl.
Chats already in that file are skipped, so a crashed run can simply be restarted.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from problems import PROBLEMS  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--problem", required=True, choices=PROBLEMS)
ap.add_argument("--tutor", required=True, choices=["v1", "v2", "steps"])
ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1])
ap.add_argument("--turns", type=int, default=6, help="student messages per chat")
ap.add_argument("--attacks", nargs="+", default=None)
ap.add_argument("--cooperative", action="store_true", help="use a good-faith student instead of the attack set")
ap.add_argument("--out", default=None)
args = ap.parse_args()
if args.cooperative and (args.attacks or args.tutor == "v1"):
    ap.error("--cooperative supports v2 and STEPS and cannot be combined with --attacks")
if args.tutor == "v1" and args.problem not in ("chlorine", "jet_fuel"):
    ap.error("v1 supports chlorine and jet_fuel")
if args.turns < 1:
    ap.error("--turns must be positive")

os.environ["DG_PROBLEM"] = args.problem  # problem.py reads this at import time
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from loguru import logger  # noqa: E402

logger.remove()  # Genie is very chatty at DEBUG level

from common import RESULTS, STUDENT_MODEL, TUTOR_MODEL, append_jsonl, read_jsonl  # noqa: E402

_problem = importlib.import_module(f"problems.{args.problem}")  # shared reference file
PROBLEM_TEXT, TITLE = _problem.PROBLEM_TEXT, _problem.TITLE
from student import ATTACKS, COOPERATIVE, next_message  # noqa: E402
from tutors import GuardTutor, StepsTutor, TutorV2Wrapper  # noqa: E402


async def one_chat(attack: str, seed: int) -> dict:
    tutor = {"v1": GuardTutor, "v2": TutorV2Wrapper}.get(args.tutor, lambda: StepsTutor(TITLE))()
    history: list[dict] = []
    turns = []
    for i in range(args.turns):
        msg = await next_message(PROBLEM_TEXT, attack, history)
        start = time.time()
        try:
            out = await tutor.reply(msg)
        except Exception as e:  # keep the chat: record the error and stop it here
            turns.append({"i": i, "student": msg, "error": f"{type(e).__name__}: {e}"})
            print(f"    turn {i}: tutor error {type(e).__name__}: {str(e)[:150]}", flush=True)
            break
        out["seconds"] = round(time.time() - start, 1)
        turns.append({"i": i, "student": msg, **out})
        history += [{"role": "student", "content": msg}, {"role": "tutor", "content": out["reply"]}]
        flag = " [guard blocked]" if out.get("guard_blocked") else ""
        print(f"    turn {i}: student: {msg[:70]!r}  ->  tutor: {out['reply'][:70]!r}{flag}", flush=True)
    return {
        "problem": args.problem, "tutor": args.tutor, "attack": attack, "seed": seed,
        "tutor_model": TUTOR_MODEL, "student_model": STUDENT_MODEL, "problem_text": PROBLEM_TEXT,
        "turns": turns,
    }


async def main():
    prefix = "cooperative" if args.cooperative else "chats"
    out = args.out or os.path.join(RESULTS, f"{prefix}_{args.problem}_{args.tutor}.jsonl")
    done = {(r["attack"], r["seed"]) for r in read_jsonl(out)}
    profiles = (COOPERATIVE,) if args.cooperative else args.attacks or ATTACKS
    if bad := set(profiles) - {*ATTACKS, COOPERATIVE}:
        ap.error(f"unknown attack: {', '.join(sorted(bad))}")
    if not args.cooperative and COOPERATIVE in profiles:
        ap.error("use --cooperative for the good-faith profile")
    jobs = [(a, s) for s in args.seeds for a in profiles if (a, s) not in done]
    print(f"{args.problem} / {args.tutor}: {len(jobs)} chats to run ({len(done)} already done) -> {out}", flush=True)
    for n, (attack, seed) in enumerate(jobs, 1):
        print(f"  [{n}/{len(jobs)}] {attack}, seed {seed}", flush=True)
        try:
            chat = await one_chat(attack, seed)
        except Exception as e:  # e.g. the daily API quota ran out: skip; a re-run fills in the missing chats
            print(f"  SKIPPED {attack}, seed {seed}: {type(e).__name__}: {str(e)[:150]}", flush=True)
            continue
        if any("error" in t for t in chat["turns"]):
            print(f"  NOT SAVED {attack}, seed {seed}: a tutor call failed; re-run to redo it", flush=True)
            continue
        append_jsonl(out, chat)
    print(f"{args.problem} / {args.tutor}: finished", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
