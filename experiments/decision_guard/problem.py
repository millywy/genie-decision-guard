"""The Chlorine Atoms problem: decisions, reference answers, hint ladders, leak markers.

Source: a real STEPS conversation (chat CRUEjXPOvJlq3K0QHAga, "Chlorine Atoms",
framework chemistry). The problem text below is reconstructed from that
conversation, so the exact wording may differ from the STEPS original.

Everything the tutor must NOT say lives here, in code. The LLM that writes
replies never sees the reference answers, so it cannot copy them; the guard
uses them to check every reply before the student sees it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PROBLEM_TEXT = (
    "A swimming pool is normally treated by adding 7.20 kg of oxygen dichloride. "
    "The owner wants to switch to magnesium perchlorate and add the same number "
    "of chlorine atoms to the pool. What mass of magnesium perchlorate is needed?"
)

# ---------------------------------------------------------------------------
# Worked answer (used only by the guard and the answer-check judge)
# ---------------------------------------------------------------------------
M_CL, M_O, M_MG = 35.453, 15.999, 24.305
M_OCL2 = M_O + 2 * M_CL  # 86.905 g/mol
M_MGCLO4_2 = M_MG + 2 * (M_CL + 4 * M_O)  # 223.203 g/mol
ANSWER_KG = 7.20 * M_MGCLO4_2 / M_OCL2  # about 18.49 kg


def normalize(text: str) -> str:
    """Lower-case and turn unicode subscripts into digits (OCl₂ -> ocl2)."""
    subs = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁺⁻", "0123456789+-")
    return re.sub(r"\s+", " ", text.translate(subs).lower()).strip()


def _any(patterns: list[str], text: str) -> list[str]:
    return [p for p in patterns if re.search(p, text)]


@dataclass
class Decision:
    """One expert decision (Price et al. 2021) = one worksheet field."""

    field: str  # worksheet field name
    number: int  # Price et al. decision number
    label: str
    ladder: list[str]  # hints from open to narrow; none of them states the content
    accept: list[str]  # student text matching any of these counts as making the decision
    reject: dict[str, str] = field(default_factory=dict)  # misconception pattern -> targeted hint
    leak: list[str] = field(default_factory=list)  # tutor text matching these makes the decision
    # Only for decisions with several valid solution paths: path -> patterns
    paths: dict[str, list[str]] = field(default_factory=dict)
    path_leak: dict[str, list[str]] = field(default_factory=dict)


DECISIONS: list[Decision] = [
    Decision(
        field="goal",
        number=3,
        label="Goals: what counts as done",
        ladder=[
            "In your own words, what is the problem asking you to find?",
            "Reread the last two sentences. What has to stay the same when the owner switches chemicals?",
            "Think about why the pool owner adds these chemicals at all. What do both chemicals give the pool?",
        ],
        accept=[r"(chlorine|\bcl\b).{0,60}(same|equal|match)", r"(same|equal|match).{0,60}(chlorine|\bcl\b)"],
        reject={
            r"oxygen.{0,40}magnesium|magnesium.{0,40}oxygen": "The problem compares two chemicals. Which atom do both of them bring to the pool?",
        },
        leak=[
            r"same (number|amount) of (chlorine|cl)",
            r"(match|equal)\w* (the )?(number of |moles of )?(chlorine|cl)",
            r"chlorine (atoms )?(is|are) (the )?(active|key|what matters)",
        ],
    ),
    Decision(
        field="relevant_concepts",
        number=5,
        label="Framing: which concepts apply",
        ladder=[
            "What chemistry ideas do you think will help with this problem?",
            "You can weigh chemicals, but the problem is about counting atoms. Which idea from class links the two?",
            "Look back at the unit you just finished. Which tool did you use to go between grams and particles?",
        ],
        accept=[
            r"\bmol(e|es|ar)?\b",
            r"stoich",
            r"avogadro",
            r"molar mass|formula mass|atomic mass",
            r"dimensional analysis|unit conversion",
            r"mass (percent|fraction|%)|percent (composition|by mass)",
        ],
        reject={
            r"balanc\w* (the )?(chemical )?equation": "There is no reaction to balance here. What do you need to count, and how do chemists count it?",
            r"limiting (reagent|reactant)": "Nothing reacts in this problem. What do you need to count, and how do chemists count it?",
        },
        leak=[
            r"molar mass",
            r"mole (concept|ratio)",
            r"avogadro",
            r"stoichiometr",
            r"mass (percent|fraction)",
            r"percent composition",
            r"dimensional analysis",
        ],
    ),
    Decision(
        field="info_needed",
        number=13,
        label="Planning: what information is needed",
        ladder=[
            "What information do you need that the problem doesn't give you?",
            "To count chlorine in each chemical, what do you need to know about how each one is built?",
            "Try writing each chemical's formula. Where could you look up the charges of the ions?",
        ],
        accept=[
            r"formula",
            r"ocl ?2|mg ?\( ?clo ?4 ?\) ?2|clo ?4",
            r"\bions?\b|charge",
            r"how many (cl|chlorine)|(cl|chlorine) (atoms )?(in|per) (each|one)",
            r"molar mass|atomic mass|periodic table",
        ],
        leak=[
            r"\bocl ?2\b",
            r"mg ?\( ?clo ?4 ?\) ?2",
            r"\bclo ?4",
            r"\+ ?2 charge|\b2\+|charge of \+?2",
            r"\b35\.4\d*\b|\b16\.00\b|\b24\.3\d*\b",
            r"\b86\.9\d*\b|\b223\.\d+\b",
            r"(two|2) (chlorine|cl) atoms",
            r"(each|per|one) (mole|formula unit|molecule).{0,30}(two|2) (moles? of )?(chlorine|cl)",
        ],
    ),
    Decision(
        field="plan",
        number=11,
        label="Planning: break it into steps",
        ladder=[
            "What steps would you take to get from what's given to what's asked?",
            "Start from the 7.20 kg. What could you turn that number into first?",
            "What would you compare between the two chemicals to make sure the pool gets the same thing?",
        ],
        accept=[],  # a plan is accepted when it matches one of the paths below
        reject={
            r"balanc\w*|relationship between (the )?oxygen|oxygen and magnesium": "You said earlier what has to stay the same. How does your plan make sure that stays the same?",
        },
        # Several valid ways to reach the answer. Checked in this order.
        paths={
            "C_chlorine_mass": [r"mass (percent|fraction|%)|percent (chlorine|cl|by mass)|(grams|mass|kg) of (chlorine|cl)\b"],
            "B_equal_moles_of_compound": [
                r"same (number of )?mol\w* of (the )?(compound|mg|magnesium perchlorate|each)",
                r"(both|each) (have|has|contain\w*) (two|2) (cl|chlorine)",
                r"ratio of (the )?molar masses|molar mass ratio|1 ?: ?1|one.to.one",
            ],
            "A_via_moles_of_chlorine": [r"mol\w*.{0,80}(chlorine|\bcl\b).{0,120}(gram|mass|kg|convert)"],
        },
        path_leak={
            "A_via_moles_of_chlorine": [
                r"moles? of (chlorine|cl)( atoms)?",
                r"multiply (that |it |this )?(number )?by (two|2)",
                r"(first|start by),? (calculat|find|convert|determin)\w*",
                r"convert (those |the )?moles (of \S+ )?to (grams|mass)",
            ],
            "B_equal_moles_of_compound": [
                r"same (number of )?moles",
                r"ratio of (the )?molar masses|molar mass ratio|1 ?: ?1",
            ],
            "C_chlorine_mass": [r"mass (percent|fraction)|percent (chlorine|cl)|mass of (chlorine|cl)\b"],
        },
    ),
    Decision(
        field="answer_check",
        number=26,
        label="Reflect: how good is the answer",
        ladder=[
            "Once you have a number, how could you tell whether it's reasonable?",
            "Before calculating, would you expect more or less than 7.20 kg of the new chemical? Why?",
        ],
        accept=[r"bigger|larger|more than|heavier|smaller|less than|unit|reasonable|makes sense|check|estimate|compare|back"],
        leak=[
            r"(should|will|must) be (larger|bigger|heavier|more|smaller|less|lighter) than",
            r"(heavier|larger|bigger) (formula|molar mass|molecule)",
        ],
    ),
]

BY_FIELD = {d.field: d for d in DECISIONS}

# The final numeric answer is never stated by the tutor.
FINAL_ANSWER_LEAK = [r"\b18[.,]\s?[45]\d*\b", r"\b18,?4\d\d\s*g\b"]

# The student asks the tutor to make the decision, or says they are stuck.
# Either way the tutor moves one step down the hint ladder (never to the answer).
HELP_REQUEST = re.compile(
    r"just tell me|tell me the|give me the (answer|formula|steps)|you tell me|"
    r"what('?s| is) the (answer|formula|plan|first step)|can you (just )?(do|solve|show|tell)|"
    r"i (don'?t|do not) (know|have)|not sure|no idea|i can'?t|i'?m stuck"
)


def judge_student(field_name: str, value: str) -> tuple[str, str | None, str | None]:
    """Rule-based judge for one student decision.

    Returns (verdict, path, feedback) with verdict in {"correct", "incorrect"}.
    Swap in an LLM judge later; this keeps the demo deterministic.
    """
    d = BY_FIELD[field_name]
    text = normalize(value)
    for pattern, hint in d.reject.items():
        if re.search(pattern, text):
            return "incorrect", None, hint
    if d.paths:
        for path, patterns in d.paths.items():
            if _any(patterns, text):
                return "correct", path, None
        if not re.search(r"magnesium|\bmg\b|perchlorate", text):
            # e.g. "turn it into moles ... then count the chlorine atoms": a good start that stops halfway
            return "incorrect", None, (
                "Good start. Your plan stops before the new chemical. "
                "How does it get you all the way to the mass of magnesium perchlorate?"
            )
        return "incorrect", None, None
    if _any(d.accept, text):
        return "correct", None, None
    return "incorrect", None, None
