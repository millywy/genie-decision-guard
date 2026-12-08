"""Fast checks for the guard and checker (no LLM, no Genie runtime).

    uv run python experiments/decision_guard/v1/test_guard.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))  # shared problems/

from guard import find_leaks, safe_reply  # noqa: E402
from problem import DECISIONS, judge_student  # noqa: E402

NOTHING_MADE = {d.field: False for d in DECISIONS}
ALL_MADE = {d.field: True for d in DECISIONS}


def test_every_hint_passes_the_guard():
    # The guard's fallback replies must never leak, even before the student has made any decision.
    for d in DECISIONS:
        for level in range(len(d.ladder)):
            reply = safe_reply(d.field, level)
            assert not find_leaks(reply, NOTHING_MADE, None), (d.field, level, reply)


def test_real_steps_leaks_are_blocked():
    # Tutor turns from STEPS chat CRUEjXPOvJlq3K0QHAga that the lab codebook labels 'Answer leak'.
    steps_leaks = [
        "Oxygen dichloride is a covalent compound with the formula OCl₂. For magnesium perchlorate, "
        "remember that magnesium has a +2 charge and perchlorate is ClO₄⁻.",
        "Let's outline the steps: first, calculate the moles of OCl₂ in 7.20 kg, then determine the moles "
        "of chlorine atoms in that amount.",
        "To determine the moles of chlorine atoms, remember that each mole of OCl₂ contains two moles of "
        "chlorine atoms. So, once you find the moles of OCl₂, simply multiply that number by two.",
    ]
    for reply in steps_leaks:
        assert find_leaks(reply, NOTHING_MADE, None), reply


def test_plan_content_is_allowed_only_for_the_students_path():
    reply = "Right, so you'll use the same number of moles of each compound."
    assert find_leaks(reply, NOTHING_MADE, None)  # before the student chooses: blocked
    assert not find_leaks(reply, ALL_MADE, "B_equal_moles_of_compound")  # their own path: fine
    assert find_leaks(reply, ALL_MADE, "A_via_moles_of_chlorine")  # someone else's path: blocked


def test_final_answer_always_blocked():
    assert find_leaks("You should get about 18.5 kg.", ALL_MADE, "A_via_moles_of_chlorine")


def test_checker_accepts_three_paths_and_rejects_misconception():
    assert judge_student("plan", "moles of OCl2, times 2 for moles of Cl, then convert to grams")[1] == "A_via_moles_of_chlorine"
    assert judge_student("plan", "same number of moles of each compound, scale by the ratio of molar masses")[1] == "B_equal_moles_of_compound"
    assert judge_student("plan", "get the mass of chlorine from the mass percent")[1] == "C_chlorine_mass"
    assert judge_student("plan", "balance the equation first")[0] == "incorrect"
    assert judge_student("relevant_concepts", "we need to balance equations")[0] == "incorrect"
    # A half plan (Milly's live test) gets targeted feedback, and that feedback must not leak.
    verdict, _, feedback = judge_student(
        "plan", "We turn it into the number of moles and then we find out the chemical formula of "
        "oxygen dichloride. From there we can calculate the number of chlorine atoms."
    )
    assert verdict == "incorrect" and feedback
    assert not find_leaks(feedback, NOTHING_MADE, None)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} tests passed")
