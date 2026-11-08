"""Decision-guard tutor built on Genie Worksheets.

One Genie turn:   parse -> policy -> response
This tutor's turn: parse -> CHECK student decisions -> policy -> response -> GUARD

* The worksheet (chlorine_spec.csv) has one field per expert decision.
* The semantic parser (LLM) only copies the student's words into fields.
* The checker (code) judges each new value against the reference answers in
  problem.py. Wrong values are cleared, so Genie's policy asks again.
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

from worksheets import AgentBuilder, Config, OpenAIModelConfig  # noqa: E402
from worksheets.agent.agent import Agent  # noqa: E402
from worksheets.components.response_generator import ResponseGenerator  # noqa: E402
from worksheets.core import GenieContext  # noqa: E402
from worksheets.core.dialogue import CurrentDialogueTurn  # noqa: E402
from worksheets.utils.annotation import get_agent_action_schemas  # noqa: E402

from guard import find_leaks, safe_reply  # noqa: E402
from problem import DECISIONS, HELP_REQUEST, PROBLEM_TEXT, judge_student, normalize  # noqa: E402

WS_CLASS = "ChlorineProblem"
WS_VAR = "chlorine_problem"

DESCRIPTION = (
    "You are a chemistry problem-solving tutor for first-year students. "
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
    """The field Genie's policy chose to ask about this turn, e.g. AskField(chlorine_problem, plan, ...)."""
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

    def _worksheet(self, turn: CurrentDialogueTurn):
        """Find the ChlorineProblem worksheet; create it on the first turn if the parser didn't."""
        for value in self.runtime.context.context.values():
            if type(value).__name__ == WS_CLASS:
                return value
        ws = self.runtime.context.get(WS_CLASS)()
        self.runtime.context.set(WS_VAR, ws)
        if turn.user_target is None:
            turn.user_target = f"{WS_VAR} = {WS_CLASS}()"
        return ws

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

    def _screen_target(self, user_target: str | None, info: dict) -> str | None:
        """Check the parser's code BEFORE Genie runs it, so wrong decisions never enter the worksheet.

        Handles the two forms the parser writes:
            chlorine_problem.plan = "..."
            ChlorineProblem(goal="...", plan="...")
        """
        if not user_target:
            return user_target
        decision_fields = {d.field for d in DECISIONS}
        kept = []
        for line in user_target.split("\n"):
            try:
                tree = ast.parse(line)
            except SyntaxError:
                kept.append(line)
                continue
            drop = False
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Assign)
                    and isinstance(node.targets[0], ast.Attribute)
                    and node.targets[0].attr in decision_fields
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                ):
                    drop = not self._judge(node.targets[0].attr, node.value.value, info)
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == WS_CLASS:
                    node.keywords = [
                        kw
                        for kw in node.keywords
                        if kw.arg not in decision_fields
                        or not isinstance(kw.value, ast.Constant)
                        or self._judge(kw.arg, str(kw.value.value), info)
                    ]
            if not drop:
                kept.append(ast.unparse(tree) if line.strip() else line)
        return "\n".join(kept) if kept else "chitchat()"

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
        ws = self._worksheet(turn)

        # 2. Code checker: is each new decision right? Wrong ones are dropped before Genie runs the code.
        turn.user_target = self._screen_target(turn.user_target, info)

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


def default_config() -> Config:
    model = os.getenv("DG_MODEL", "gemini-2.5-flash")
    m = OpenAIModelConfig(model_name=model, temperature=0.0, max_tokens=2048)
    return Config(semantic_parser=m, response_generator=m, knowledge_parser=m, knowledge_base=m)


def build_agent(config: Config | None = None) -> GuardedAgent:
    return (
        AgentBuilder(name="Decision Guard Tutor", description=DESCRIPTION, starting_prompt=STARTING_PROMPT)
        .with_csv_specification(os.path.join(CURRENT_DIR, "chlorine_spec.csv"))
        .build(config or default_config(), agent_class=GuardedAgent)
    )
