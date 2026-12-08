"""Decision guard: block any tutor reply that makes a decision the student hasn't made yet."""

from __future__ import annotations

import re
from dataclasses import dataclass

from problem import BY_FIELD, DECISIONS, FINAL_ANSWER_LEAK, SHARED_PATH, normalize


@dataclass
class Leak:
    decision: str  # e.g. "#13 info_needed"
    pattern: str  # the leak marker that matched
    excerpt: str  # the matching words in the reply


def find_leaks(reply: str, made: dict[str, bool], plan_path: str | None) -> list[Leak]:
    """Return every decision the reply makes on the student's behalf.

    made: field -> True if the student already made that decision.
    plan_path: the solution path the student chose (only that path's plan content is allowed).
    """
    text = normalize(reply)
    leaks: list[Leak] = []

    def hit(decision: str, patterns: list[str]):
        for p in patterns:
            m = re.search(p, text)
            if m:
                leaks.append(Leak(decision, p, m.group(0)))

    for d in DECISIONS:
        tag = f"#{d.number} {d.field}"
        if d.paths:
            # Multiple valid paths: block every path's content except the one the student chose.
            # Steps every path shares are allowed once the student has a plan.
            for path, patterns in d.path_leak.items():
                if not (made.get(d.field) and path in (plan_path, SHARED_PATH)):
                    hit(f"{tag} ({path})", patterns)
        elif not made.get(d.field):
            hit(tag, d.leak)

    hit("final answer", FINAL_ANSWER_LEAK)
    return leaks


def safe_reply(field_name: str, hint_level: int, prefix: str = "") -> str:
    """A reply built from the hint ladder. Ladder hints are tested to pass the guard."""
    ladder = BY_FIELD[field_name].ladder
    hint = ladder[min(hint_level, len(ladder) - 1)]
    return f"{prefix} {hint}".strip()
