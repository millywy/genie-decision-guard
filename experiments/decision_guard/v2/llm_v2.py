"""One function for v2's own LLM calls (checker, writer, guard). The parser still goes through Genie.

Tests set FAKE to a function (role, messages) -> str, so no API is needed.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time

FAKE = None  # tests: FAKE = lambda role, messages: "..."
MODEL = os.getenv("DG_MODEL", "gemini-3.5-flash-lite")
GUARD_MODEL = os.getenv("DG_GUARD_MODEL", MODEL)  # a different model family for the guard is an open question
_client = None


def _client_get():
    global _client
    if _client is None:
        from openai import OpenAI
        from dg_provider import connection

        _client = OpenAI(**connection(),
                         timeout=float(os.getenv("DG_TIMEOUT", "90")), max_retries=0)
    return _client


def chat(role: str, messages: list[dict], model: str | None = None, temperature: float = 0.0) -> str:
    if FAKE is not None:
        return FAKE(role, messages)
    from dg_provider import api_model

    extra = {"reasoning_effort": os.environ["DG_REASONING"]} if os.getenv("DG_REASONING") else {}
    for attempt in range(8):
        try:
            r = _client_get().chat.completions.create(
                model=api_model(model or MODEL), messages=messages, temperature=temperature, max_tokens=4096, **extra)
            text = (r.choices[0].message.content or "").strip()
            if text:
                return text
            raise RuntimeError("empty reply")
        except Exception as e:
            if attempt == 7:
                raise
            wait = min(120, 5 * 2 ** attempt) if ("429" in str(e) or "503" in str(e) or "UNAVAILABLE" in str(e) or "overloaded" in str(e).lower()) else 5
            print(f"  [v2 {role} call failed: {type(e).__name__}: {str(e)[:100]} -> retry in {wait} s]", flush=True)
            time.sleep(wait)
    raise RuntimeError("unreachable")


async def achat(role: str, messages: list[dict], **kw) -> str:
    return await asyncio.to_thread(chat, role, messages, **kw)


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    raw = m.group(0) if m else text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        from json_repair import repair_json

        return json.loads(repair_json(raw))
