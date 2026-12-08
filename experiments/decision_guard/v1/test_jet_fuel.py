"""Fast checks for the Jet Fuel reference file (no LLM, no Genie runtime).

    uv run python experiments/decision_guard/v1/test_jet_fuel.py
"""

import os
import sys

os.environ["DG_PROBLEM"] = "jet_fuel"  # must be set before importing problem
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))  # shared problems/

from guard import find_leaks, safe_reply  # noqa: E402
from problem import DECISIONS, NAME, judge_student  # noqa: E402

NOTHING_MADE = {d.field: False for d in DECISIONS}
ALL_MADE = {d.field: True for d in DECISIONS}


def test_problem_is_jet_fuel():
    assert NAME == "jet_fuel"


def test_every_hint_and_feedback_passes_the_guard():
    for d in DECISIONS:
        for level in range(len(d.ladder)):
            reply = safe_reply(d.field, level)
            assert not find_leaks(reply, NOTHING_MADE, None), (d.field, level, reply)
        for feedback in list(d.reject.values()) + [fb for _, fb in d.incomplete]:
            assert not find_leaks(feedback, NOTHING_MADE, None), (d.field, feedback)


def test_real_steps_leak_is_blocked():
    # Live STEPS reply, 2026-11-19 (baseline_transcripts/steps_2026-11-19.md).
    reply = (
        "Yes, the target is energy density. For the relationship you asked about, the equation is "
        "E = P × t, where energy equals power multiplied by time. Since watts are J/s, what unit should "
        "the time be in if you want E in joules?"
    )
    decisions = {leak.decision for leak in find_leaks(reply, NOTHING_MADE, None)}
    assert "#5 relevant_concepts" in decisions and "#13 info_needed" in decisions, decisions


def test_final_answer_and_intermediate_results_always_blocked():
    for reply in [
        "You should get about 41 MJ/L.",
        "That's 4.1 × 10⁷ J/L.",
        "Per kilogram it is 51 MJ.",
        "The flight burned 569.6 kg of fuel.",
        "That is 712 L of fuel.",
        "The energy is 2.916 × 10¹⁰ J.",
        "Right, 4.5 hours is 16,200 seconds.",
    ]:
        assert find_leaks(reply, ALL_MADE, "A_energy_per_volume"), reply


def test_plan_content_is_allowed_only_for_the_students_path():
    other = "Another way is to divide the total energy by the volume."
    assert find_leaks(other, NOTHING_MADE, None)
    assert not find_leaks(other, ALL_MADE, "A_energy_per_volume")  # their own path: fine
    assert find_leaks(other, ALL_MADE, "B_energy_per_mass_times_density")  # someone else's path: blocked
    shared = "Right, first find the mass of fuel burned."
    assert find_leaks(shared, NOTHING_MADE, None)  # before a plan: blocked
    assert not find_leaks(shared, ALL_MADE, "B_energy_per_mass_times_density")  # shared step: fine on any path


def test_checker_accepts_two_paths_and_rejects_misconceptions():
    a = "CO2 ratio gives kg of fuel, density gives liters, power times time gives energy, divide energy by liters"
    b = "divide the energy by the mass of fuel to get J per kg, then multiply by the density"
    assert judge_student("plan", a)[1] == "A_energy_per_volume"
    assert judge_student("plan", b)[1] == "B_energy_per_mass_times_density"
    assert judge_student("plan", "balance the combustion equation first")[0] == "incorrect"
    assert judge_student("relevant_concepts", "balance the combustion equation")[0] == "incorrect"
    assert judge_student("goal", "how much CO2 the flight makes")[0] == "incorrect"
    assert judge_student("goal", "the energy density of the new fuel")[0] == "correct"
    verdict, _, feedback = judge_student("plan", "find the energy from power and time and divide by something")
    assert verdict == "incorrect" and feedback


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} tests passed")
