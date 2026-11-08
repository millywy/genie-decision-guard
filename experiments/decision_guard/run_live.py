"""Chat with the decision-guard tutor using Gemini (needs LLM_API_KEY in .env).

    uv run python experiments/decision_guard/run_live.py --ping   # 1 API call: is the key working?
    uv run python experiments/decision_guard/run_live.py          # chat; type 'exit' to stop

Each turn prints what the parser wrote, what the checker decided, which field
the policy asked, the raw LLM reply, and whether the guard blocked it.
The full trace is saved to experiments/decision_guard/live_trace.md.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from loguru import logger

logger.remove()
CURRENT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, CURRENT_DIR)

from tutor_agent import build_agent, default_config, format_turn  # noqa: E402


def ping() -> None:
    from worksheets.llm.llm import get_llm_client

    model = default_config().response_generator.model_name
    reply = get_llm_client(model=model, temperature=0.0).invoke("Reply with the single word OK.")
    print(f"{model} says: {reply.content}")


async def chat() -> None:
    agent = build_agent()
    log = [f"# Live trace\n\n**Tutor:** {agent.starting_prompt}\n"]
    print(f"\nTutor: {agent.starting_prompt}\n")
    while True:
        user = input("You: ").strip()
        if user in {"exit", "quit"}:
            break
        if not user:
            continue
        await agent.generate_next_turn(user)
        lines = format_turn(agent.trace[-1])
        log.extend(lines)
        print("\n".join(lines[1:-1]))  # the debug lines
        print(f"\nTutor: {agent.trace[-1]['reply']}\n")
    path = os.path.join(CURRENT_DIR, "live_trace.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    print(f"Saved {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ping", action="store_true", help="check the API key with one tiny call")
    args = ap.parse_args()
    ping() if args.ping else asyncio.run(chat())
