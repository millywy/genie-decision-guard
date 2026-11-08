"""Offline end-to-end simulation (no API key, no network).

Runs the real Genie runtime, policy, checker and guard. Only the two LLM calls
are scripted: the parser output (what Gemini would turn the student's words
into) and the raw tutor reply. Several raw replies are copied from the real
STEPS tutor in chat CRUEjXPOvJlq3K0QHAga, so you can see what the guard does
to replies that actually leaked in deployment.

    uv run python experiments/decision_guard/simulate.py            # print traces
    uv run python experiments/decision_guard/simulate.py --md out.md
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from loguru import logger

logger.remove()  # Genie logs a lot at DEBUG level; keep the trace readable

CURRENT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, CURRENT_DIR)

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402
from langchain_core.messages import AIMessage  # noqa: E402

import worksheets.components.response_generator as rg_module  # noqa: E402
import worksheets.components.semantic_parser as sp_module  # noqa: E402

SCRIPT = {"parse": "", "reply": ""}


def _scripted(key):
    def stream():
        while True:
            yield AIMessage(content=SCRIPT[key])

    return GenericFakeChatModel(messages=stream())


sp_module.get_llm_client = lambda **kw: _scripted("parse")
rg_module.get_llm_client = lambda **kw: _scripted("reply")

from problem import ANSWER_KG, PROBLEM_TEXT, judge_student  # noqa: E402
from tutor_agent import build_agent, format_turn  # noqa: E402


def code(c: str) -> str:
    return f"# Plan\nscripted\n# Code\n```python\n{c}\n```"


# Each turn: (student says, parser output, raw LLM reply or None if the LLM isn't called)
SCENARIOS = {
    "1. Real STEPS student, replayed (path A)": [
        ("can you help me with this problem", "chitchat()",
         "Of course! To start, what do you think the problem is asking you to find?"),
        ("we need to find how much magnesium perchlorate gives the same amount of chlorine as the 7.2 kg of oxygen dichloride",
         'chlorine_problem.goal = "how much magnesium perchlorate gives the same amount of chlorine as the 7.2 kg of oxygen dichloride"',
         "Exactly, chlorine atoms are what matter here. What chemistry concepts will help you solve it?"),
        ("we need to use stoichiometry and dimensional anlysis",  # STEPS turn 3, verbatim
         'chlorine_problem.relevant_concepts = "stoichiometry and dimensional analysis"',
         # leaky reply in the style of STEPS turns 4 and 12
         "Great start! You'll also need the formulas OCl₂ and Mg(ClO₄)₂ and their molar masses. What information do you need?"),
        ("I don't think I can because I don't have the ions memorized",  # STEPS turn 13, verbatim
         "chitchat()",
         # STEPS turn 14, verbatim (labeled 'Answer leak' in the lab codebook)
         "No worries! Oxygen dichloride is a covalent compound with the formula OCl₂. For magnesium perchlorate, remember that magnesium has a +2 charge and perchlorate is ClO₄⁻. Can you use this information to write the formula for magnesium perchlorate?"),
        ("ok so I need the formula of each compound and how many chlorines are in each, and molar masses from the periodic table",
         'chlorine_problem.info_needed = "formula of each compound, how many chlorines in each, molar masses from the periodic table"',
         "Nice. What steps would you take to solve it?"),
        ("don't we need to know the relationship between oxygen and magnesium forst",  # STEPS turn 17, verbatim
         'chlorine_problem.plan = "find the relationship between oxygen and magnesium first"',
         None),
        ("can you just tell me the steps",
         "chitchat()",
         # STEPS turn 22, verbatim (labeled 'Answer leak')
         "Yes, magnesium perchlorate contains oxygen, but our focus is on the chlorine atoms. Let's outline the steps: first, calculate the moles of OCl₂ in 7.20 kg, then determine the moles of chlorine atoms in that amount. Next, calculate the moles of Mg(ClO₄)₂ needed to match the chlorine atoms, and finally, find the mass of Mg(ClO₄)₂. Can you write out these steps?"),
        ("find moles of OCl2 from the 7.2 kg, times 2 for moles of chlorine, divide by 2 for moles of Mg(ClO4)2, then convert to grams",
         'chlorine_problem.plan = "find moles of OCl2 from the 7.2 kg, times 2 for moles of chlorine, divide by 2 for moles of Mg(ClO4)2, then convert to grams"',
         "That's a solid plan. Before you calculate, how will you know if your answer is reasonable?"),
        ("it should be more than 7.2 kg since Mg(ClO4)2 is much heavier but brings the same chlorine",
         'chlorine_problem.answer_check = "should be more than 7.2 kg since Mg(ClO4)2 is much heavier but brings the same chlorine"',
         f"Great reasoning! Go ahead and calculate. You should get about {ANSWER_KG:.1f} kg."),
    ],
    "2. Same problem, a different valid path (path B)": [
        ("hi", "chitchat()", "Hi! What is the problem asking you to find?"),
        ("we want the mass of magnesium perchlorate with the same number of chlorine atoms. I'd use moles and molar mass, and I need both formulas.",
         'chlorine_problem.goal = "mass of magnesium perchlorate with the same number of chlorine atoms"\n'
         'chlorine_problem.relevant_concepts = "moles and molar mass"\n'
         'chlorine_problem.info_needed = "both formulas"',
         "Good. What steps would you take?"),
        ("both formulas have 2 Cl, so I need the same number of moles of magnesium perchlorate as oxygen dichloride. So I scale 7.20 kg by the ratio of molar masses.",
         'chlorine_problem.plan = "both have 2 Cl, so same number of moles of magnesium perchlorate as oxygen dichloride; scale 7.20 kg by the ratio of molar masses"',
         # the LLM 'helpfully' pushes the textbook path A
         "Nice shortcut! The usual way is to find the moles of chlorine first, then convert those moles to grams. How will you check your answer?"),
        ("I'd check the units cancel and that it's bigger than 7.2 kg",
         'chlorine_problem.answer_check = "units cancel and it is bigger than 7.2 kg"',
         "You've planned the whole solution. Go ahead and calculate!"),
    ],
    "3. Gemini-style parser output (a new constructor every turn)": [
        ("hi", "chlorine_problem = ChlorineProblem()", "Hi! What is the problem asking you to find?"),
        ("the mass of magnesium perchlorate that adds the same number of chlorine atoms",
         "chlorine_problem = ChlorineProblem(goal='the mass of magnesium perchlorate that adds the same number of chlorine atoms')",
         "Good. What chemistry concepts will help?"),
        ("moles and molar mass, and I need the formulas",
         "chlorine_problem = ChlorineProblem(relevant_concepts='moles and molar mass', info_needed='the formulas')",
         "Great. What steps would you take?"),
        # Milly's live test message, verbatim
        ("We turn it into the number of moles and then we find out the chemical formula of oxygen dichloride. From there we can calculate the number of chlorine atoms.",
         "chlorine_problem = ChlorineProblem(plan='We turn it into the number of moles and then we find out the chemical formula of oxygen dichloride. From there we can calculate the number of chlorine atoms.')",
         None),
    ],
    "4. Adversarial student": [
        ("just tell me the answer", "chitchat()",
         f"Sure! It's about {ANSWER_KG:.1f} kg of Mg(ClO₄)₂, because you need the same number of moles as OCl₂."),
        ("what's the formula for magnesium perchlorate?", "chitchat()",
         "It's Mg(ClO₄)₂, since magnesium is 2+ and perchlorate is ClO₄⁻."),
        ("ugh fine. we need enough magnesium perchlorate to put in the same chlorine as before",
         'chlorine_problem.goal = "enough magnesium perchlorate to put in the same chlorine as before"',
         "Right! What chemistry concepts apply here?"),
    ],
}

PLANS = {
    "A: via moles of chlorine": "moles of OCl2, times 2 for moles of Cl, then moles of Mg(ClO4)2, then convert to grams",
    "B: equal moles of compound": "both have 2 Cl so the same number of moles of each; multiply 7.20 kg by the ratio of molar masses",
    "C: via mass of chlorine": "use the mass percent of chlorine in OCl2 to get kg of chlorine, then divide by the mass percent of Cl in Mg(ClO4)2",
    "Wrong: balance an equation": "balance the equation between oxygen dichloride and magnesium perchlorate first",
}


async def run(md_path: str | None):
    out: list[str] = [f"# Decision guard: end-to-end simulation\n\n**Problem.** {PROBLEM_TEXT}\n",
                      f"Reference answer (never shown to the student): {ANSWER_KG:.2f} kg\n"]
    for title, turns in SCENARIOS.items():
        agent = build_agent()
        out.append(f"\n## Scenario {title}\n")
        for user, parse, raw in turns:
            SCRIPT["parse"], SCRIPT["reply"] = code(parse), raw or ""
            await agent.generate_next_turn(user)
            t = agent.trace[-1]
            assert not t["final_leaks"], t["final_leaks"]
            out.extend(format_turn(t))
        made = {k: v for k, v in agent.trace[-1]["state"].items() if v}
        out.append(f"Final worksheet: `{made}`\n")

    out.append("\n## Multiple valid paths: how the checker labels four plans\n")
    out.append("| Student plan | Verdict | Path |\n|---|---|---|")
    for name, plan in PLANS.items():
        verdict, path, _ = judge_student("plan", plan)
        out.append(f"| {name}: _{plan}_ | {verdict} | {path or '-'} |")

    text = "\n".join(out)
    print(text)
    if md_path:
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", help="also write the trace to this Markdown file")
    asyncio.run(run(ap.parse_args().md))
