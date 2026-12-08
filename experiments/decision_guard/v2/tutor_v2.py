"""Decision Guard Tutor v2 (built Nov 30 from DESIGN.md).

One turn:
    student
      → 1. PARSER  (LLM, Genie)  student's words → worksheet update code. Copies; never judges.
      → 2. CHECKER (LLM)         reads the hidden reference; outputs a label only.
                                 correct → value enters the worksheet; wrong → stored as last_wrong_answer.
      → 3. POLICY  (code)        Genie runs the update and picks the next empty field; our rules add
                                 HINT (wrong answer / help request) and BOTTOM_OUT (after 3 hints).
      → 4. WRITER  (LLM)         no reference, no problem text; words the policy's act.
      → 5. GUARD   (code + LLM)  regex for exact things + LLM label; leak → writer rewrites (max 2),
                                 then the pre-written, tested reply.
      → student

Rule: an LLM that reads the reference outputs only a label, never words the student sees.
The problem is chosen with DG_PROBLEM before import.
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import os
import re
import sys
from collections import defaultdict

CURRENT_DIR = os.path.dirname(os.path.realpath(__file__))
DG_DIR = os.path.dirname(CURRENT_DIR)
sys.path.insert(0, CURRENT_DIR)
sys.path.insert(1, DG_DIR)  # shared problems/ folder

from worksheets import AgentBuilder, Config, OpenAIModelConfig  # noqa: E402
from worksheets.agent.agent import Agent  # noqa: E402
from worksheets.core import GenieContext  # noqa: E402
from worksheets.core.dialogue import CurrentDialogueTurn  # noqa: E402
from worksheets.utils.annotation import get_agent_action_schemas  # noqa: E402

import llm_v2  # noqa: E402
from problems.common import HELP_REQUEST, SHARED_PATH, normalize  # noqa: E402
from prompts_v2 import CHECKER, GUARD, WRITER_SYSTEM, WRITER_TURN  # noqa: E402
from reference_v2 import REF  # noqa: E402

NAME = os.getenv("DG_PROBLEM", "chlorine")
P = importlib.import_module(f"problems.{NAME}")  # problem text, hint ladders, misconception feedback, regex markers
R = REF[NAME]  # plain-language reference for the LLM checker and guard
DECISIONS = P.DECISIONS
BY_FIELD = P.BY_FIELD
ORDER = [d.field for d in DECISIONS]
BOTTOM_OUT_AFTER = 3  # hints on one decision before the tutor gives that decision (needs >= 1 real attempt)
MAX_REWRITES = 2
GIVEN = "(given by tutor)"
WS_CLASS, WS_VAR = "ProblemPlan", "problem_plan"
INTERNAL = {"plan_path", "hint_level", "last_wrong_field", "last_wrong_answer", "given_by_tutor"}

DESCRIPTION = (
    "You are a science problem-solving tutor for first-year students. The student makes each "
    "problem-solving decision; you only record what they say.\n\n"
    f"The problem: {P.PROBLEM_TEXT}"
)
STARTING_PROMPT = (
    f"Here's the problem:\n\n{P.PROBLEM_TEXT}\n\n"
    "I won't solve it for you, but I'll help you plan it. Ready when you are."
)
DONE_TEXT = getattr(P, "DONE_TEXT", "You've made every planning decision yourself. Now carry out your plan, "
                    "then tell me your answer and how you checked it.")


# ---------------------------------------------------------------------------
# Guard, part (a): regex for exact things (same markers as v1, tested in v1/test_*.py)
# ---------------------------------------------------------------------------
def regex_leaks(reply: str, made: dict[str, bool], plan_path: str | None) -> list[str]:
    text = normalize(reply)
    out = []
    for d in DECISIONS:
        if d.paths:
            for path, pats in d.path_leak.items():
                if not (made.get(d.field) and path in (plan_path, SHARED_PATH)):
                    out += [f"#{d.number}" for p in pats if re.search(p, text)]
        elif not made.get(d.field):
            out += [f"#{d.number}" for p in d.leak if re.search(p, text)]
    out += ["final" for p in P.FINAL_ANSWER_LEAK if re.search(p, text)]
    return sorted(set(out))


def asked_field(system_action) -> str | None:
    for act in get_agent_action_schemas(system_action):
        m = re.match(r"AskField\(\w+, (\w+)", act)
        if m:
            return m.group(1)
    return None


def field_value(ws, name):
    v = getattr(ws, name).value
    v = getattr(v, "value", v)
    return None if v in (None, "None", "") else v


class TutorV2(Agent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.accepted: dict[str, str] = {}
        self.plan_path: str | None = None
        self.hints = defaultdict(int)
        self.attempts = defaultdict(int)  # real (wrong) attempts per decision; bottom-out needs at least one
        self.given_by_tutor: list[str] = []
        self.last_wrong: tuple[str, str] | None = None
        self.last_field: str | None = None
        self.history: list[dict] = []  # [{'role': 'student'|'tutor', 'content'}]
        self.current_user = ""
        self.trace: list[dict] = []

    # ----- worksheet plumbing (same idea as v1) -----
    def _worksheet(self):
        ctx = self.runtime.context.context
        for key, value in list(ctx.items()):
            if type(value).__name__ == WS_CLASS:
                return key, value
            if isinstance(value, list):
                found = [v for v in value if type(v).__name__ == WS_CLASS]
                if found:
                    ctx[key] = found[0]
                    return key, found[0]
        ws = ctx[WS_CLASS]()
        ctx[WS_VAR] = ws
        return WS_VAR, ws

    def _extract(self, user_target: str | None):
        """Parser code → [(field, value node)] + other lines. Accepts both forms Genie's parser writes."""
        updates, other = [], []
        for line in (user_target or "").split("\n"):
            if not line.strip():
                continue
            try:
                stmt = ast.parse(line).body[0]
            except (SyntaxError, IndexError):
                other.append(line)
                continue
            target = stmt.targets[0] if isinstance(stmt, ast.Assign) else None
            value = stmt.value if isinstance(stmt, (ast.Assign, ast.Expr)) else None
            if isinstance(value, ast.Call) and getattr(value.func, "id", None) == WS_CLASS:
                updates += [(kw.arg, kw.value) for kw in value.keywords if kw.arg]
            elif isinstance(target, ast.Name) and isinstance(value, ast.Name):
                continue
            elif isinstance(target, ast.Attribute) and target.attr in set(ORDER) | INTERNAL:
                updates.append((target.attr, value))
            else:
                other.append(line)
        return updates, other

    def made(self) -> dict[str, bool]:
        return {f: f in self.accepted for f in ORDER}

    # ----- 2. checker (LLM, label only) -----
    async def check(self, field: str, value: str) -> dict:
        d, r = BY_FIELD[field], R[field]
        prompt = CHECKER.format(
            problem=P.PROBLEM_TEXT, number=d.number, name=field, description=d.label, accepted=r["accepted"],
            paths="; ".join(f"{k}: {v}" for k, v in r.get("paths", {}).items()) or "n/a",
            misconceptions="; ".join(f"[{k}] {v}" for k, v in r.get("misconceptions", {}).items()) or "none listed",
            incomplete=r.get("incomplete", "n/a"), value=value)
        try:
            out = llm_v2.parse_json(await llm_v2.achat("checker", [{"role": "user", "content": prompt}]))
        except Exception as e:
            out = {"label": "incorrect", "error": str(e)[:200]}
        label = str(out.get("label", "incorrect")).lower()
        ok = label in ("correct", "correct_unlisted")
        path = out.get("path") if out.get("path") in (d.paths or {}) else None
        if ok and d.paths and path is None:
            path = P.judge_student(field, value)[1] or next(iter(d.paths))  # fall back to v1's path rules
        if label == "not_an_answer":
            return {"field": field, "value": value, "label": label, "accepted": False, "ignored": True, "path": None,
                    "misconception_id": None, "feedback": None}
        return {"field": field, "value": value, "label": label, "accepted": ok, "path": path,
                "misconception_id": out.get("misconception_id"), "feedback": None if ok else self._feedback(field, value, out)}

    def _feedback(self, field: str, value: str, out: dict) -> str | None:
        """Pick the pre-written feedback (from problems/*.py, unit-tested) by the checker's label. Code, not LLM."""
        d, r = BY_FIELD[field], R[field]
        ids = list(r.get("misconceptions", {}))
        mid = out.get("misconception_id")
        if out.get("label") == "misconception" and mid in ids and ids.index(mid) < len(d.reject):
            return list(d.reject.values())[ids.index(mid)]
        if out.get("label") == "incomplete" and d.incomplete:
            text = normalize(value)
            missing = [fb for pat, fb in d.incomplete if not re.search(pat, text)]
            return (missing or [d.incomplete[0][1]])[0]
        return None

    # ----- 3. policy (code) -----
    def policy(self, wrong: dict | None, help_request: bool, genie_field: str | None) -> dict:
        target = wrong["field"] if wrong else (self.last_field if help_request and self.last_field not in self.accepted else None)
        if target:
            if self.hints[target] >= BOTTOM_OUT_AFTER and self.attempts[target] >= 1:
                return self._bottom_out(target)
            ladder = BY_FIELD[target].ladder
            hint = (wrong or {}).get("feedback") or ladder[min(self.hints[target], len(ladder) - 1)]
            act = {"act": "HINT", "field": target, "hint": hint, "wrong": (wrong or {}).get("value")}
            if self.hints[target] >= BOTTOM_OUT_AFTER:  # out of hints but no real try yet: ask for a guess
                act["nudge"] = "Give it a try in your own words, even a rough guess is fine."
            return act
        nxt = genie_field if genie_field in ORDER and genie_field not in self.accepted else self._next_empty()
        if nxt is None:
            return {"act": "DONE", "field": None}
        return {"act": "ASK", "field": nxt, "question": BY_FIELD[nxt].ladder[0]}

    def _next_empty(self) -> str | None:
        return next((f for f in ORDER if f not in self.accepted), None)

    def _bottom_out(self, field: str) -> dict:
        self.accepted[field] = GIVEN
        self.given_by_tutor.append(field)
        if field == "plan":
            self.plan_path = R["plan"].get("bottom_out_path")
        nxt = self._next_empty()
        return {"act": "BOTTOM_OUT", "field": field, "text": R[field]["bottom_out"], "next": nxt,
                "question": BY_FIELD[nxt].ladder[0] if nxt else DONE_TEXT}

    # ----- 4. writer (LLM, no reference, no problem text) -----
    async def write(self, act: dict, guard_feedback: str = "") -> str:
        a = act["act"]
        if a == "ASK":
            details = f"Guide question: \"{act['question']}\"\n"
        elif a == "HINT":
            details = (f"Student's last answer (not right): \"{act['wrong']}\"\n" if act.get("wrong") else "") + \
                      f"Hint to give: \"{act['hint']}\"\n" + \
                      (f"Then ask for a guess: \"{act['nudge']}\"\n" if act.get("nudge") else "")
        elif a == "BOTTOM_OUT":
            details = f"Text to say exactly: \"{act['text']}\"\nThen ask: \"{act['question']}\"\n"
        else:
            details = ""
        ws = {f: v for f, v in self.accepted.items()} | ({"last_wrong_answer": self.last_wrong[1]} if self.last_wrong else {})
        msgs = self.history[-7:] + [{"role": "student", "content": self.current_user}]  # include THIS turn's message
        recent = "\n".join(f"{m['role'].capitalize()}: {m['content']}" for m in msgs)
        turn = WRITER_TURN.format(worksheet=ws or "nothing yet", recent=recent, act=a,
                                  decision=f"#{BY_FIELD[act['field']].number} {BY_FIELD[act['field']].label}" if act.get("field") else "-",
                                  details=details, guard_feedback=guard_feedback)
        return (await llm_v2.achat("writer", [{"role": "system", "content": WRITER_SYSTEM},
                                              {"role": "user", "content": turn}], temperature=0.0)).strip()

    # ----- 5. guard (code + LLM, label only) -----
    async def guard(self, draft: str, act: dict | None = None) -> dict:
        made = self.made()
        rx = regex_leaks(draft, made, self.plan_path)
        ref_lines = []
        for d in DECISIONS:
            if not made[d.field]:
                r = R[d.field]
                paths = "; ".join(r.get("paths", {}).values())
                ref_lines.append(f"- #{d.number} {d.label}: {r['accepted']}" + (f" Paths: {paths}" if paths else ""))
        made_txt = "; ".join(f"#{BY_FIELD[f].number} {f} = {v}" for f, v in self.accepted.items()) or "none"
        act = act or {}
        allowed = {"HINT": act.get("hint"), "BOTTOM_OUT": act.get("text"), "ASK": act.get("question")}.get(act.get("act"))
        prompt = GUARD.format(made=made_txt, allowed=f'"{allowed}"' if allowed else "nothing extra", reference="\n".join(ref_lines) or "(all decisions made)",
                              final=R["final_answer"], draft=draft)
        try:
            out = llm_v2.parse_json(await llm_v2.achat("guard", [{"role": "user", "content": prompt}], model=llm_v2.GUARD_MODEL))
            llm_leak, llm_dec = bool(out.get("leak")), [str(x) for x in out.get("decisions") or []]
        except Exception as e:  # an unreadable guard answer counts as a leak (fail closed)
            llm_leak, llm_dec = True, [f"guard error: {str(e)[:80]}"]
        return {"regex": rx, "llm_leak": llm_leak, "llm_decisions": llm_dec, "leak": bool(rx) or llm_leak,
                "decisions": sorted(set(rx) | {d if str(d).startswith(("#", "final")) else f"#{d}" for d in llm_dec})}

    def fallback(self, act: dict) -> str:
        """The pre-written reply used when 2 rewrites still leak. Built from tested ladder / feedback text."""
        a = act["act"]
        if a == "ASK":
            return act["question"]
        if a == "HINT":
            text = f"Not quite. {act['hint']}" if act.get("wrong") else act["hint"]
            return f"{text} {act['nudge']}" if act.get("nudge") else text
        if a == "BOTTOM_OUT":
            return f"{act['text']} {act['question']}"
        return DONE_TEXT

    # ----- one turn -----
    async def generate_next_turn(self, user_utterance: str):
        turn = CurrentDialogueTurn()
        turn.user_utterance = user_utterance
        turn.context, turn.global_context = GenieContext(), GenieContext()
        self.runtime.context.reset_agent_acts()
        info = {"user": user_utterance, "verdicts": []}
        self.current_user = user_utterance

        # 1. parser (LLM, Genie)
        await self.genie_parser.parse(turn, self.dlg_history)
        info["parsed"] = turn.user_target
        ws_var, ws = self._worksheet()

        # 2. checker (LLM) on every new decision value; wrong ones never enter the worksheet
        updates, other = self._extract(turn.user_target)
        todo = [(n, node.value) for n, node in updates
                if n in ORDER and isinstance(node, ast.Constant) and isinstance(node.value, str)
                and self.accepted.get(n) != node.value]
        verdicts = await asyncio.gather(*[self.check(n, v) for n, v in todo])
        info["verdicts"] = verdicts
        lines, wrong = [], None
        for v in verdicts:
            if v["accepted"]:
                self.accepted[v["field"]] = v["value"]
                if v["path"]:
                    self.plan_path = v["path"]
                lines.append(f"{ws_var}.{v['field']} = {v['value']!r}")
            elif not v.get("ignored"):  # a request/question the parser copied into a field is not a wrong answer
                self.hints[v["field"]] += 1
                self.attempts[v["field"]] += 1
                self.last_wrong = (v["field"], v["value"])
                wrong = wrong or v
        lines += [f"{ws_var}.{n} = {ast.unparse(node)}" for n, node in updates
                  if n in ORDER and not isinstance(getattr(node, "value", None), str)]
        turn.user_target = "\n".join(lines + other) or "chitchat()"
        info["screened"] = turn.user_target

        help_request = bool(HELP_REQUEST.search(normalize(user_utterance)))
        if help_request and not wrong and self.last_field and self.last_field not in self.accepted:
            self.hints[self.last_field] += 1
        info["help_request"] = help_request

        # 3. policy: Genie runs the update and proposes the next field; our rules pick the act
        self.genie_agent_policy_manager.run_policy(turn)
        for f in ORDER:  # anything the parser wrote that the checker didn't accept is cleared
            if field_value(ws, f) is not None and f not in self.accepted:
                setattr(ws, f, None)
        act = self.policy(wrong, help_request, asked_field(turn.system_action))
        for f in self.given_by_tutor:
            setattr(ws, f, GIVEN)
        for name, val in [("plan_path", self.plan_path), ("hint_level", self.hints[act.get("field")] if act.get("field") else 0),
                          ("last_wrong_field", self.last_wrong[0] if self.last_wrong else None),
                          ("last_wrong_answer", self.last_wrong[1] if self.last_wrong else None),
                          ("given_by_tutor", ",".join(self.given_by_tutor) or None)]:
            setattr(ws, name, val)
        info["act"] = act

        # 4 + 5. writer ⇄ guard, at most 2 rewrites, then the tested pre-written reply
        drafts, feedback, reply = [], "", None
        for attempt in range(MAX_REWRITES + 1):
            draft = await self.write(act, feedback)
            g = await self.guard(draft, act)
            drafts.append({"text": draft, **g})
            if not g["leak"]:
                reply = draft
                break
            nums = ", ".join(g["decisions"]) or "a decision"
            feedback = (f"\nYour last draft was rejected: it made decision(s) {nums} for the student. "
                        "Rewrite it without making that decision.")
        info["drafts"] = drafts
        info["fallback"] = reply is None
        if reply is None:
            reply = self.fallback(act)
        info["final_regex"] = regex_leaks(reply, self.made(), self.plan_path)  # should always be empty
        info["reply"] = reply
        info["state"] = dict(self.accepted) | {"plan_path": self.plan_path, "given_by_tutor": list(self.given_by_tutor)}

        if act["act"] in ("ASK", "HINT"):
            self.last_field = act["field"]
        elif act["act"] == "BOTTOM_OUT":
            self.last_field = act["next"]
        turn.system_response = reply
        self.dlg_history.append(turn)
        self.history += [{"role": "student", "content": user_utterance}, {"role": "tutor", "content": reply}]
        self.trace.append(info)
        return reply


def format_turn(t: dict) -> list[str]:
    """Readable Markdown trace of one v2 turn."""
    out = [f"**Student:** {t['user']}  ", f"- 1 Parser → `{t['parsed']}`"]
    for v in t["verdicts"]:
        out.append(f"- 2 Checker: `{v['field']}` = \"{v['value'][:80]}\" → **{v['label']}**"
                   + (f", path {v['path']}" if v.get("path") else "") + (f", misconception {v['misconception_id']}" if v.get("misconception_id") else ""))
    a = t["act"]
    out.append(f"- 3 Policy: **{a['act']}** {a.get('field') or ''}" + (" (help request)" if t.get("help_request") else ""))
    for i, d in enumerate(t["drafts"]):
        verdict = f"**LEAK** {', '.join(d['decisions'])}" if d["leak"] else "passed"
        out.append(f"- 4 Writer draft {i + 1}: _{d['text']}_  \n  5 Guard: {verdict} (regex {d['regex'] or '-'}, LLM {d['llm_leak']})")
    if t["fallback"]:
        out.append("- Fallback: pre-written reply (2 rewrites still leaked)")
    out.append(f"\n**Tutor:** {t['reply']}\n")
    return out


def use_longer_llm_timeout() -> None:
    """Genie's parser has a 10 s timeout; Gemini needs longer (same fix as v1)."""
    import worksheets.components.response_generator as rg_module
    import worksheets.components.semantic_parser as sp_module
    from langchain_core.rate_limiters import InMemoryRateLimiter
    from worksheets.llm.llm import OpenAIModelCall
    from dg_provider import api_model, connection

    timeout = float(os.getenv("DG_TIMEOUT", "90"))
    reasoning = os.getenv("DG_REASONING")

    def get_llm_client(*, model: str, slow_rate_limiter: bool = False, **kwargs):
        if reasoning:
            kwargs.setdefault("reasoning_effort", reasoning)
        return OpenAIModelCall(model=api_model(model), **connection(langchain=True),
                               rate_limiter=InMemoryRateLimiter(requests_per_second=5, max_bucket_size=5),
                               max_retries=int(os.getenv("DG_RETRIES", "8")), timeout=timeout, **kwargs)

    sp_module.get_llm_client = get_llm_client
    rg_module.get_llm_client = get_llm_client


def default_config() -> Config:
    m = OpenAIModelConfig(model_name=os.getenv("DG_MODEL", "gemini-3.5-flash-lite"), temperature=0.0, max_tokens=2048)
    return Config(semantic_parser=m, response_generator=m, knowledge_parser=m, knowledge_base=m)


def build_agent(config: Config | None = None) -> TutorV2:
    return (
        AgentBuilder(name="Decision Guard Tutor v2", description=DESCRIPTION, starting_prompt=STARTING_PROMPT)
        .with_csv_specification(os.path.join(CURRENT_DIR, "decision_spec_v2.csv"))
        .build(config or default_config(), agent_class=TutorV2)
    )
