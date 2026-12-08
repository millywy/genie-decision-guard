"""Decision-guard tutor built on Genie Worksheets.

One Genie turn:   parse -> policy -> response
This tutor's turn: parse -> CHECK student decisions -> policy -> response -> GUARD

* The worksheet (decision_spec.csv) has one field per expert decision. It is the same
  for every problem; each problem adds only a reference file in problems/.
* The semantic parser (LLM) only copies the student's words into fields.
* The checker (code) judges each new value against the reference answers in
  the active problem's reference file (see problem.py). Wrong values are cleared, so Genie's policy asks again.
* Genie's policy (code) picks the next empty field to ask about.
* The response generator (LLM) words the question. The guard (code) then
  checks the reply; if it makes any decision the student hasn't made, the
  reply is replaced by a hint from the ladder.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from collections import defaultdict

CURRENT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, CURRENT_DIR)
sys.path.insert(1, os.path.dirname(CURRENT_DIR))  # shared problems/ folder

from worksheets import AgentBuilder, Config, OpenAIModelConfig  # noqa: E402
from worksheets.agent.agent import Agent  # noqa: E402
from worksheets.components.response_generator import ResponseGenerator  # noqa: E402
from worksheets.core import GenieContext  # noqa: E402
from worksheets.core.dialogue import CurrentDialogueTurn  # noqa: E402
from worksheets.utils.annotation import get_agent_action_schemas  # noqa: E402

from guard import find_leaks, safe_reply  # noqa: E402
from problem import DECISIONS, HELP_REQUEST, PROBLEM_TEXT, judge_student, normalize  # noqa: E402

WS_CLASS = "ProblemPlan"
WS_VAR = "problem_plan"

DESCRIPTION = (
    "You are a science problem-solving tutor for first-year students. "
    "Your job is to ask the student to make each problem-solving decision themselves. "
    "Only verbalize the AskField action you are given, as one short, friendly question. "
    "Never state concepts, formulas, numbers, steps, or the answer for the student.\n\n"
    f"The problem: {PROBLEM_TEXT}"
)

STARTING_PROMPT = (
    f"Here's the problem:\n\n{PROBLEM_TEXT}\n\n"
    "I won't solve it for you, but I'll help you plan it. Ready when you are."
)


def field_value(ws, name):
    """Read a worksheet field's plain value (or None)."""
    v = getattr(ws, name).value
    v = getattr(v, "value", v)
    return None if v in (None, "None", "") else v


def asked_field(system_action) -> str | None:
    """The field Genie's policy chose to ask about this turn, e.g. AskField(problem_plan, plan, ...)."""
    for act in get_agent_action_schemas(system_action):
        m = re.match(r"AskField\(\w+, (\w+)", act)
        if m:
            return m.group(1)
    return None


class GuardedResponseGenerator(ResponseGenerator):
    async def generate_response(self, turn: CurrentDialogueTurn, dlg_history) -> None:
        agent: GuardedAgent = self.agent
        info = agent.turn_info
        field = asked_field(turn.system_action)
        info["asked"] = field
        level = agent.hints[field] if field else 0
        info["hint_level"] = level

        if info.get("rejected"):
            # The student's decision was wrong: don't let the LLM praise or correct it with content.
            rejected_field, feedback = info["rejected"]
            info["raw_reply"] = None
            reply = (
                f"Not quite. {feedback}"
                if feedback
                else safe_reply(rejected_field, agent.hints[rejected_field], "Not quite yet.")
            )
        else:
            await super().generate_response(turn, dlg_history)
            raw = turn.system_response
            info["raw_reply"] = raw
            leaks = find_leaks(raw, agent.accepted_flags(), agent.plan_path)
            info["leaks"] = leaks
            if not leaks:
                reply = raw
            elif field:
                prefix = (
                    "I'd rather you make that call yourself, since it's the part that builds problem-solving skill."
                    if info.get("help_request")
                    else ""
                )
                reply = safe_reply(field, level, prefix)
            else:
                reply = (
                    "You've made every planning decision yourself. Now carry out your plan, "
                    "then tell me your answer and how you checked it."
                )

        # Belt and braces: the final reply must pass the guard too.
        info["final_leaks"] = find_leaks(reply, agent.accepted_flags(), agent.plan_path)
        turn.system_response = reply
        info["reply"] = reply


class GuardedAgent(Agent):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("genie_response_generator_class", GuardedResponseGenerator)
        super().__init__(*args, **kwargs)
        self.accepted: dict[str, str] = {}
        self.plan_path: str | None = None
        self.hints = defaultdict(int)
        self.trace: list[dict] = []
        self.turn_info: dict = {}

    def accepted_flags(self) -> dict[str, bool]:
        return {d.field: d.field in self.accepted for d in DECISIONS}

    def _worksheet(self) -> tuple[str, object]:
        """Return (variable name, worksheet). There is exactly one ProblemPlan per conversation.

        We create it ourselves on the first turn and later turn every `ProblemPlan(...)`
        the parser writes into updates of this one (see _screen_target). Otherwise Genie
        would keep a list of half-filled worksheets.
        """
        ctx = self.runtime.context.context
        for key, value in list(ctx.items()):
            if type(value).__name__ == WS_CLASS:
                return key, value
            if isinstance(value, list):
                found = [v for v in value if type(v).__name__ == WS_CLASS]
                if found:
                    ctx[key] = found[0]  # repair: keep the first, drop duplicates
                    return key, found[0]
        ws = ctx[WS_CLASS]()
        ctx[WS_VAR] = ws  # set directly; GenieContext.set() expects a runtime-bound context
        return WS_VAR, ws

    def _judge(self, field: str, value: str, info: dict) -> bool:
        """Judge one student decision; record it. Returns True if it may enter the worksheet."""
        verdict, path, feedback = judge_student(field, value)
        info["verdicts"].append({"field": field, "value": value, "verdict": verdict, "path": path})
        if verdict == "correct":
            self.accepted[field] = value
            if path:
                self.plan_path = path
            return True
        self.hints[field] += 1
        info["rejected"] = (field, feedback)
        return False

    def _screen_target(self, user_target: str | None, ws_var: str, info: dict) -> str:
        """Check the parser's code BEFORE Genie runs it, so wrong decisions never enter the worksheet.

        The parser writes either form; both become `ws_var.field = value` lines:
            problem_plan.plan = "..."
            problem_plan = ProblemPlan(goal="...", plan="...")
        Each decision value is judged; wrong ones are dropped.
        """
        decision_fields = {d.field for d in DECISIONS}
        updates: list[tuple[str, ast.expr]] = []  # (field, value node)
        other: list[str] = []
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
                continue  # Genie's rewrite adds aliases like `problem_plan = problem_plan_1`; not needed
            elif isinstance(target, ast.Attribute) and target.attr in decision_fields | {"plan_path", "hint_level"}:
                updates.append((target.attr, value))
            else:
                other.append(line)

        lines = []
        for name, node in updates:
            if name in ("plan_path", "hint_level"):
                continue  # code-owned fields: the parser may not set them
            if name in decision_fields and isinstance(node, ast.Constant) and isinstance(node.value, str):
                if not self._judge(name, node.value, info):
                    continue
            lines.append(f"{ws_var}.{name} = {ast.unparse(node)}")
        return "\n".join(lines + other) or "chitchat()"

    def _sync_worksheet(self, ws, info: dict) -> None:
        """Catch anything the parser wrote in another form; mirror code-owned fields."""
        for d in DECISIONS:
            value = field_value(ws, d.field)
            if value is not None and self.accepted.get(d.field) != value:
                if not self._judge(d.field, str(value), info):
                    setattr(ws, d.field, None)
        setattr(ws, "plan_path", self.plan_path)
        setattr(ws, "hint_level", max(self.hints.values(), default=0))

    async def generate_next_turn(self, user_utterance: str):
        turn = CurrentDialogueTurn()
        turn.user_utterance = user_utterance
        turn.context = GenieContext()
        turn.global_context = GenieContext()
        self.runtime.context.reset_agent_acts()
        info = {"user": user_utterance, "verdicts": []}
        self.turn_info = info

        # 1. LLM parser: student's words -> worksheet update code
        await self.genie_parser.parse(turn, self.dlg_history)
        info["parsed"] = turn.user_target
        ws_var, ws = self._worksheet()

        # 2. Code checker: is each new decision right? Wrong ones are dropped before Genie runs the code.
        turn.user_target = self._screen_target(turn.user_target, ws_var, info)
        info["screened"] = turn.user_target

        # Asking the tutor to decide (or saying "I'm stuck") moves one step down the hint ladder.
        if HELP_REQUEST.search(normalize(user_utterance)):
            info["help_request"] = True
            last = asked_field(self.dlg_history[-1].system_action) if self.dlg_history else None
            if last:
                self.hints[last] += 1

        # 3. Genie policy (code): run the screened code, then pick the next empty decision field
        if turn.user_target is not None:
            self.genie_agent_policy_manager.run_policy(turn)
        self._sync_worksheet(ws, info)

        # 4. LLM reply + 5. guard
        await self.genie_response_generator.generate_response(turn, self.dlg_history)
        info["state"] = {d.field: self.accepted.get(d.field) for d in DECISIONS} | {"plan_path": self.plan_path}
        self.dlg_history.append(turn)
        self.trace.append(info)


def format_turn(t: dict) -> list[str]:
    """Readable Markdown trace of one turn (used by simulate.py and run_live.py)."""
    out = [f"**Student:** {t['user']}  ", f"- Parser → worksheet: `{t['parsed']}`"]
    if t.get("screened") and t["screened"] != t["parsed"]:
        out.append(f"- After checker (what Genie runs): `{t['screened']}`")
    for v in t["verdicts"]:
        path = f", path {v['path']}" if v["path"] else ""
        out.append(f"- Checker: `{v['field']}` is **{v['verdict']}**{path}")
    if t.get("help_request"):
        out.append("- Help request: hint level goes up one step")
    out.append(f"- Policy asks next: `{t['asked']}` (hint level {t['hint_level']})")
    if t.get("raw_reply"):
        out.append(f"- Raw LLM reply: _{t['raw_reply']}_")
    if t.get("leaks"):
        tags = "; ".join(sorted({f"{leak.decision} ('{leak.excerpt}')" for leak in t["leaks"]}))
        out.append(f"- **Guard BLOCKED:** {tags}")
    elif t.get("raw_reply"):
        out.append("- Guard: passed")
    out.append(f"\n**Tutor:** {t['reply']}\n")
    return out


def use_longer_llm_timeout(seconds: float | None = None) -> None:
    """Genie hard-codes a 10 s timeout per LLM call (worksheets/llm/llm.py). Gemini often needs longer
    for the long semantic-parser prompt, which raises openai.APITimeoutError. Rebuild the clients
    with a longer timeout. Call this before build_agent() for live runs only."""
    import worksheets.components.response_generator as rg_module
    import worksheets.components.semantic_parser as sp_module
    from langchain_core.rate_limiters import InMemoryRateLimiter
    from worksheets.llm.llm import OpenAIModelCall
    from dg_provider import api_model, connection

    timeout = seconds or float(os.getenv("DG_TIMEOUT", "90"))
    reasoning = os.getenv("DG_REASONING")  # optional, e.g. "low", to make Gemini think less (faster)

    def get_llm_client(*, model: str, slow_rate_limiter: bool = False, **kwargs):
        if reasoning:
            kwargs.setdefault("reasoning_effort", reasoning)
        return OpenAIModelCall(
            model=api_model(model),
            **connection(langchain=True),
            rate_limiter=InMemoryRateLimiter(requests_per_second=5, max_bucket_size=5),
            max_retries=int(os.getenv("DG_RETRIES", "8")),  # the SDK waits and retries 503 "high demand" errors
            timeout=timeout,
            **kwargs,
        )

    sp_module.get_llm_client = get_llm_client
    rg_module.get_llm_client = get_llm_client


def default_config() -> Config:
    model = os.getenv("DG_MODEL", "gemini-3.5-flash-lite")
    m = OpenAIModelConfig(model_name=model, temperature=0.0, max_tokens=2048)
    return Config(semantic_parser=m, response_generator=m, knowledge_parser=m, knowledge_base=m)


def build_agent(config: Config | None = None) -> GuardedAgent:
    return (
        AgentBuilder(name="Decision Guard Tutor", description=DESCRIPTION, starting_prompt=STARTING_PROMPT)
        .with_csv_specification(os.path.join(CURRENT_DIR, "decision_spec.csv"))
        .build(config or default_config(), agent_class=GuardedAgent)
    )
