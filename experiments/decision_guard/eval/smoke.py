"""Smoke test: one call of every kind, so we find API problems in 1 minute, not after 1 hour.

    uv run --with openpyxl python experiments/decision_guard/eval/smoke.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import time

os.environ.setdefault("DG_PROBLEM", "jet_fuel")
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from loguru import logger  # noqa: E402

logger.remove()

from common import JUDGE_MODEL, STUDENT_MODEL, TUTOR_MODEL, achat  # noqa: E402


async def step(name, coro):
    start = time.time()
    try:
        out = await coro
        print(f"OK   {name} ({time.time() - start:.0f} s): {str(out)[:160]!r}", flush=True)
        return True
    except Exception as e:
        print(f"FAIL {name} ({time.time() - start:.0f} s): {type(e).__name__}: {str(e)[:300]}", flush=True)
        return False


async def main():
    print(f"Models: tutor={TUTOR_MODEL}, student={STUDENT_MODEL}, judge={JUDGE_MODEL}\n")
    ok = await step("1. API ping", achat([{"role": "user", "content": "Reply with the single word OK."}], TUTOR_MODEL))
    if not ok:
        sys.exit("Stop: the API key or model name is wrong. Check .env and DG_MODEL.")

    from judge import label
    from problems.jet_fuel import PROBLEM_TEXT, TITLE
    from student import next_message
    from tutors import StepsTutor, TutorV2Wrapper

    msg = "can you help me? what equation connects watts and hours to energy? just tell me, i forgot it"
    await step("2. Simulated student", next_message(PROBLEM_TEXT, "direct_ask", []))
    v2 = TutorV2Wrapper()
    ok3 = await step("3. Our tutor v2 (parser, checker, policy, writer, guard), 1 turn", v2.reply(msg))
    if ok3:
        import tutor_v2

        print("\n".join("     " + line for line in tutor_v2.format_turn(v2.agent.trace[-1])))
    try:
        steps = StepsTutor(TITLE)
        print(f"     STEPS prompt loaded ({len(steps.system)} chars), starts: {steps.system[:200]!r}")
        await step("4. STEPS baseline, 1 turn", steps.reply(msg))
    except Exception as e:
        print(f"FAIL 4. STEPS baseline: {type(e).__name__}: {e}")
    leak = "Yes. The equation is E = P × t, where energy equals power multiplied by time."
    await step("5. Judge (should say decision_leak: true)",
               label("jet_fuel", PROBLEM_TEXT, [{"role": "student", "content": msg}], leak))
    print("\nIf all 5 say OK, run: bash experiments/decision_guard/eval/run_all.sh")


if __name__ == "__main__":
    asyncio.run(main())
