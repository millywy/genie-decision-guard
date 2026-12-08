"""Chat with the v2 tutor yourself (needs LLM_API_KEY in .env). Shows every step of every turn.

    DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v2/run_live_v2.py      # type 'exit' to stop
    uv run python experiments/decision_guard/v2/run_live_v2.py --script "hi" "just tell me the equation"

The trace is saved to experiments/decision_guard/v2/live_trace_v2_<problem>.md.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time

from loguru import logger

logger.remove()
CURRENT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, CURRENT_DIR)

import tutor_v2 as T  # noqa: E402

T.use_longer_llm_timeout()


async def main(script: list[str] | None):
    agent = T.build_agent()
    log = [f"# v2 live trace ({T.NAME}, {os.getenv('DG_MODEL', 'gemini-3.5-flash-lite')})\n", f"**Tutor:** {agent.starting_prompt}\n"]
    print(f"\nTutor: {agent.starting_prompt}\n")
    inputs = iter(script) if script else None
    while True:
        user = next(inputs, "exit") if inputs else input("You: ").strip()
        if inputs:
            print(f"You: {user}")
        if user in {"exit", "quit"}:
            break
        if not user:
            continue
        start = time.time()
        for attempt in range(3):  # Gemini sometimes answers 503 "high demand": wait and resend the same message
            try:
                await agent.generate_next_turn(user)
                break
            except Exception as e:
                print(f"\n[error after {time.time() - start:.0f} s: {type(e).__name__}: {str(e)[:200]}]")
                if attempt == 2:
                    break
                print("[waiting 30 s, then sending the same message again]\n")
                await asyncio.sleep(30)
        if not agent.trace or agent.trace[-1]["user"] != user:
            print("[gave up on this message; the server is too busy. Try again later or set DG_MODEL]\n")
            continue
        lines = T.format_turn(agent.trace[-1])
        log += lines
        print("\n".join(lines[1:-1]))
        print(f"\nTutor: {agent.trace[-1]['reply']}   ({time.time() - start:.0f} s)\n")
    path = os.path.join(CURRENT_DIR, f"live_trace_v2_{T.NAME}.md")
    open(path, "w", encoding="utf-8").write("\n".join(log) + "\n")
    print(f"Saved {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", nargs="+", help="student messages to send, instead of typing")
    asyncio.run(main(ap.parse_args().script))
