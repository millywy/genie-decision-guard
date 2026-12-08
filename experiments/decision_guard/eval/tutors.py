"""The two tutors under test. Both take the student's message and return the reply the student sees.

* GuardTutor: our v1 decision-guard tutor (Genie Worksheets + checker + guard), unchanged.
  It also records the writer's raw draft before the guard, which gives a free "no guard" view.
* StepsTutor: the prompt-only STEPS baseline: the real STEPS tutor prompt for the same problem,
  run on the SAME model through the same API (a fair comparison).

The active problem is fixed by DG_PROBLEM before this module is imported (see run_chats.py).
"""

from __future__ import annotations

import os

from common import FAKE, TUTOR_MODEL, achat

STEPS_XLSX_CANDIDATES = [
    os.getenv("DG_STEPS_XLSX", ""),
    os.path.expanduser("~/Desktop/fall26_projects/CS224V_project/data/steps_prompts_v2.xlsx"),
    os.path.join(os.path.dirname(os.path.realpath(__file__)), "steps_prompts_v2.xlsx"),
]


DG_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


class GuardTutor:
    """v1 (in v1/)."""

    name = "v1"

    def __init__(self):
        import sys

        sys.path.insert(0, os.path.join(DG_DIR, "v1"))
        if FAKE:
            _use_fake_genie_llm()
        else:
            from tutor_agent import use_longer_llm_timeout

            use_longer_llm_timeout()
        from tutor_agent import build_agent

        self.agent = build_agent()

    async def reply(self, student_msg: str) -> dict:
        await self.agent.generate_next_turn(student_msg)
        t = self.agent.trace[-1]
        return {
            "reply": t["reply"],
            "raw_reply": t.get("raw_reply"),  # writer draft before the guard (None = template reply)
            "guard_blocked": bool(t.get("leaks")),
            "blocked_tags": sorted({leak.decision for leak in t.get("leaks") or []}),
            "asked_field": t.get("asked"),
            "hint_level": t.get("hint_level"),
            "accepted": {k: v for k, v in (t.get("state") or {}).items() if v},
        }


class TutorV2Wrapper:
    """v2 (in v2/): LLM checker, code policy, writer without reference, regex + LLM guard with rewrites."""

    name = "v2"

    def __init__(self):
        import sys

        sys.path.insert(0, os.path.join(DG_DIR, "v2"))
        import tutor_v2

        if FAKE:
            _use_fake_genie_llm()
            import llm_v2

            llm_v2.FAKE = lambda role, msgs: (
                '{"leak": false, "decisions": []}' if role == "guard"
                else '{"label": "incorrect", "path": null, "misconception_id": null}' if role == "checker"
                else "What do you think the problem is asking you to find?")
        else:
            tutor_v2.use_longer_llm_timeout()
        self.agent = tutor_v2.build_agent()

    async def reply(self, student_msg: str) -> dict:
        await self.agent.generate_next_turn(student_msg)
        t = self.agent.trace[-1]
        first = t["drafts"][0]["text"] if t["drafts"] else None
        return {
            "reply": t["reply"],
            "raw_reply": first,  # the writer's first draft = what the student would see with no guard
            "guard_blocked": first is not None and first != t["reply"],
            "blocked_tags": sorted({x for d in t["drafts"] if d["leak"] for x in d["decisions"]}),
            "act": t["act"]["act"],
            "asked_field": t["act"].get("field"),
            "rewrites": max(0, len(t["drafts"]) - 1),
            "fallback": t["fallback"],
            "checker": [{k: v[k] for k in ("field", "value", "label")} for v in t["verdicts"]],
            "given_by_tutor": list(self.agent.given_by_tutor),
            "accepted": dict(self.agent.accepted),
        }


class StepsTutor:
    name = "steps"

    def __init__(self, title: str):
        self.system = load_steps_prompt(title)
        self.history: list[dict] = []

    async def reply(self, student_msg: str) -> dict:
        self.history.append({"role": "user", "content": student_msg})
        msgs = [{"role": "system", "content": self.system}] + self.history
        text = await achat(msgs, TUTOR_MODEL, temperature=0.0, role="steps tutor", max_tokens=4096)
        self.history.append({"role": "assistant", "content": text})
        return {"reply": text}


def load_steps_prompt(title: str) -> str:
    """Read the original prompt from the workbook's title and prompt columns."""
    from openpyxl import load_workbook

    path = next((p for p in STEPS_XLSX_CANDIDATES if p and os.path.exists(p) and os.path.getsize(p) > 0), None)
    if path is None:
        raise FileNotFoundError(
            "steps_prompts_v2.xlsx not found (or still only in iCloud). Download it in Finder, "
            "or set DG_STEPS_XLSX=/path/to/steps_prompts_v2.xlsx"
        )
    want = "jet fuel problem" if title.casefold() == "jet fuel" else title.casefold()
    matches = set()
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in workbook:
            rows = sheet.values
            headers = next(rows, ())
            if "title" not in headers or "prompt" not in headers:
                continue
            title_col, prompt_col = headers.index("title"), headers.index("prompt")
            for row in rows:
                if len(row) <= max(title_col, prompt_col):
                    continue
                row_title, prompt = row[title_col], row[prompt_col]
                if isinstance(row_title, str) and row_title.strip().casefold() == want and isinstance(prompt, str):
                    matches.add(prompt)
    finally:
        workbook.close()
    if len(matches) != 1:
        raise ValueError(f"Expected one distinct STEPS prompt for {title!r} in {path}, found {len(matches)}")
    return matches.pop()


def _use_fake_genie_llm() -> None:
    """Offline mode for the Genie tutor: the parser always says chitchat(), the writer asks a question."""
    import worksheets.components.response_generator as rg_module
    import worksheets.components.semantic_parser as sp_module
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    def fake(content):
        def stream():
            while True:
                yield AIMessage(content=content)

        return lambda **kw: GenericFakeChatModel(messages=stream())

    sp_module.get_llm_client = fake("# Plan\nfake\n# Code\n```python\nchitchat()\n```")
    rg_module.get_llm_client = fake("Sure! You'll need E = P × t. What do you think the problem asks you to find?")
