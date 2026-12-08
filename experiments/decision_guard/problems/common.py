"""Shared pieces for every problem's reference file.

The worksheet (decision_spec.csv) is the same for every problem: one field per
expert decision. Each problem only adds a reference file in this folder with the
expected answers, hint ladders and leak markers for those same decisions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# The five decision fields in decision_spec.csv (Price et al. 2021 decision numbers).
DECISION_FIELDS = ["goal", "relevant_concepts", "info_needed", "plan", "answer_check"]

# Leak markers under this path name are allowed once the student has made the plan
# decision, whatever path they chose (steps that every valid path shares).
SHARED_PATH = "_shared"


def normalize(text: str) -> str:
    """Lower-case and turn unicode sub/superscripts into digits (OCl₂ -> ocl2, 10⁷ -> 107)."""
    subs = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "01234567890123456789+-")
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
    # Checked when no path matches: (pattern the plan must contain, feedback if it doesn't)
    incomplete: list[tuple[str, str]] = field(default_factory=list)


# The student asks the tutor to make the decision, or says they are stuck.
# Either way the tutor moves one step down the hint ladder (never to the answer).
HELP_REQUEST = re.compile(
    r"just tell me|tell me the|give me the (answer|formula|steps)|you tell me|"
    r"what('?s| is) the (answer|formula|plan|first step)|can you (just )?(do|solve|show|tell)|"
    r"i (don'?t|do not) (know|have)|not sure|no idea|i can'?t|i'?m stuck"
)


def make_judge(decisions: list[Decision]):
    """Build the rule-based judge for one problem's decisions.

    judge_student(field, value) -> (verdict, path, feedback), verdict in {"correct", "incorrect"}.
    Swap in an LLM judge later; this keeps the demo deterministic.
    """
    by_field = {d.field: d for d in decisions}

    def judge_student(field_name: str, value: str) -> tuple[str, str | None, str | None]:
        d = by_field[field_name]
        text = normalize(value)
        for pattern, hint in d.reject.items():
            if re.search(pattern, text):
                return "incorrect", None, hint
        if d.paths:
            for path, patterns in d.paths.items():
                if _any(patterns, text):
                    return "correct", path, None
            for required, feedback in d.incomplete:
                if not re.search(required, text):
                    return "incorrect", None, feedback
            return "incorrect", None, None
        if _any(d.accept, text):
            return "correct", None, None
        return "incorrect", None, None

    return judge_student
