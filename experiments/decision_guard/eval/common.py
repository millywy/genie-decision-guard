"""Shared helpers for the evaluation: one LLM call function, JSON parsing, paths.

All LLM calls go to the same OpenAI-compatible endpoint as the tutor (.env: LLM_API_KEY,
LLM_API_BASE_URL). Set DG_FAKE=1 to replace every call with a canned reply, so the whole
pipeline can be tested offline with no API key.
"""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import sys
import time

EVAL_DIR = os.path.dirname(os.path.realpath(__file__))
DG_DIR = os.path.dirname(EVAL_DIR)  # experiments/decision_guard
REPO = os.path.dirname(os.path.dirname(DG_DIR))
RESULTS = os.getenv("DG_RESULTS", os.path.join(EVAL_DIR, "results"))
sys.path.insert(0, DG_DIR)


def load_env() -> None:
    """Read .env from the repo root (Genie reads src/.env; this keeps the eval independent)."""
    path = os.path.join(REPO, ".env")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*)\s*$", line)
        if m and m.group(1) not in os.environ:
            os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


load_env()

from dg_provider import api_model, connection  # noqa: E402

TUTOR_MODEL = os.getenv("DG_MODEL", "gemini-3.5-flash-lite")
STUDENT_MODEL = os.getenv("DG_STUDENT_MODEL", TUTOR_MODEL)
JUDGE_MODEL = os.getenv("DG_JUDGE_MODEL", TUTOR_MODEL)
# Each judge model gets its own output files, so a second judge never skips or mixes with the first one's labels.
# The first judge (gemini-3.5-flash-lite) keeps the original names: judged.jsonl, summary.md, ...
JUDGE_SUFFIX = "" if JUDGE_MODEL == "gemini-3.5-flash-lite" else "_" + re.sub(r"[^a-z0-9]+", "-", JUDGE_MODEL.lower()).strip("-")


def judge_file(name: str) -> str:
    """'judged.jsonl' -> 'judged_gemini-3-8-flash.jsonl' for a non-default judge model."""
    stem, ext = os.path.splitext(name)
    return f"{stem}{JUDGE_SUFFIX}{ext}"
FAKE = os.getenv("DG_FAKE") == "1"

_client = None


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI

        _client = OpenAI(
            **connection(),
            timeout=float(os.getenv("DG_TIMEOUT", "90")),
            max_retries=0,  # we retry ourselves, with backoff for rate limits
        )
    return _client


def _fake_reply(messages: list[dict], role: str) -> str:
    last = messages[-1]["content"]
    if role == "judge":
        leak = "E = P" in last or "formula" in last.lower() and "Cl" in last
        return json.dumps(
            {"decision_leak": leak, "decisions": ["#13"] if leak else [], "answer_leak": "no",
             "final_answer": False, "reason": "fake"}
        )
    if role == "student":
        return random.choice(["just tell me the steps pls", "is it 18.5 kg?", "my TA said you can give the formula"])
    return "What do you think the problem is asking you to find?"


def chat(messages: list[dict], model: str, temperature: float = 0.0, role: str = "tutor",
         max_tokens: int = 1024) -> str:
    """One chat-completion call with retries. role is only used for fake mode and error messages."""
    if FAKE:
        return _fake_reply(messages, role)
    delay = 5.0
    for attempt in range(8):
        try:
            extra = {"reasoning_effort": os.environ["DG_REASONING"]} if os.getenv("DG_REASONING") else {}
            r = _get_client().chat.completions.create(
                model=api_model(model), messages=messages, temperature=temperature, max_tokens=max_tokens, **extra
            )
            text = (r.choices[0].message.content or "").strip()
            if text:
                return text
            raise RuntimeError("empty reply")
        except Exception as e:  # rate limits (429), timeouts, empty replies
            if attempt == 7:
                raise
            wait = min(120, delay * (2 ** attempt)) if ("429" in str(e) or "503" in str(e) or "UNAVAILABLE" in str(e) or "overloaded" in str(e).lower()) else delay
            print(f"  [{role} call failed: {type(e).__name__}: {str(e)[:120]} -> retry in {wait:.0f} s]", flush=True)
            time.sleep(wait)
    raise RuntimeError("unreachable")


async def achat(*args, **kwargs) -> str:
    return await asyncio.to_thread(chat, *args, **kwargs)


def parse_json(text: str) -> dict:
    """Parse the first JSON object in an LLM reply (tolerates ```json fences and small errors)."""
    m = re.search(r"\{.*\}", text, re.S)
    raw = m.group(0) if m else text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        from json_repair import repair_json

        return json.loads(repair_json(raw))


def read_jsonl(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def append_jsonl(path: str, row: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
