"""Reference file for the STEPS "Jet Fuel" problem: reference answers, hint ladders, leak markers.

Problem text copied from the live STEPS course (CHEM 11 test course, 2026-11-19).
The expected answers below were worked out from the problem text. TODO: check them
against the expected answers listed in the STEPS Jet Fuel tutor prompt.

Same five decisions as every other problem (decision_spec.csv); only the content changes.
The LLM that writes replies never sees this file.
"""

from __future__ import annotations

from .common import HELP_REQUEST, SHARED_PATH, Decision, make_judge, normalize  # noqa: F401

NAME = "jet_fuel"
TITLE = "Jet Fuel"

PROBLEM_TEXT = (
    "JetBlue is evaluating whether a new jet fuel has a higher energy density than their original "
    "jet fuel. This new jet fuel has a mass density of 0.80 kg/L. If 1.5 kg of this new jet fuel "
    "produces 3.16 kg of carbon dioxide and a 4.5-hour flight from San Francisco to Honolulu produces "
    "1200 kg of carbon dioxide, what is the energy density of this new fuel? Note that a commercial "
    "jet requires 1.8×10⁶ watts to operate."
)

# ---------------------------------------------------------------------------
# Worked answer (used only by the guard and the answer-check judge)
# ---------------------------------------------------------------------------
CO2_FLIGHT_KG, CO2_PER_SAMPLE_KG, SAMPLE_FUEL_KG = 1200.0, 3.16, 1.5
DENSITY_KG_PER_L, POWER_W, HOURS = 0.80, 1.8e6, 4.5

FUEL_KG = CO2_FLIGHT_KG * SAMPLE_FUEL_KG / CO2_PER_SAMPLE_KG  # about 569.6 kg
FUEL_L = FUEL_KG / DENSITY_KG_PER_L  # about 712.0 L
ENERGY_J = POWER_W * HOURS * 3600  # 2.916e10 J
ANSWER_J_PER_L = ENERGY_J / FUEL_L  # about 4.10e7 J/L (41 MJ/L)
ANSWER_J_PER_KG = ENERGY_J / FUEL_KG  # about 5.12e7 J/kg, if a student reports energy per mass
ANSWER_TEXT = f"{ANSWER_J_PER_L:.3g} J/L ({ANSWER_J_PER_L / 1e6:.0f} MJ/L)"


DECISIONS: list[Decision] = [
    Decision(
        field="goal",
        number=3,
        label="Goals: what counts as done",
        ladder=[
            "In your own words, what is the problem asking you to find?",
            "Reread the question sentence. What property of the new fuel does JetBlue want to know?",
            "Energy density compares two amounts. Which two quantities do you think it compares here?",
        ],
        accept=[
            r"energy density",
            r"energy (per|/|for each|in each) (lit(er|re)|volume|unit|kg|kilogram|mass)",
            r"\b(j|joules?|mj)\s?(/|per)\s?(l\b|lit|kg)",
        ],
        reject={
            r"(how much|amount of|mass of|total) (co2|carbon dioxide)|co2 emissions": (
                "The CO₂ amounts are already given. Reread the question sentence. "
                "What does JetBlue want to know about the new fuel?"
            ),
        },
        leak=[
            r"energy (per|/|for each|divided by) (lit(er|re)|unit (of )?volume|volume)",
            r"\bj ?/ ?l\b|joules? per lit|\bmj ?/ ?l\b",
        ],
    ),
    Decision(
        field="relevant_concepts",
        number=5,
        label="Framing: which concepts apply",
        ladder=[
            "What science ideas do you think will help with this problem?",
            "The problem gives you watts and hours, but asks about energy. Which idea from class links them?",
            "The problem also tells you how much CO₂ a small sample of fuel makes. "
            "How could that help with the whole flight?",
        ],
        accept=[
            r"power|watt|\be ?= ?p",
            r"ratio|proportion",
            r"density",
            r"unit conversion|dimensional analysis|convert\w* units",
            r"\bmol(e|es)?\b|stoich",
        ],
        reject={
            r"balanc\w* (the )?(combustion |chemical )?equation|combustion (reaction|equation)": (
                "You don't know the fuel's formula, and you don't need it. "
                "Which numbers in the problem already connect the fuel and the CO₂?"
            ),
        },
        leak=[
            r"\be ?= ?p ?(x|×|\*|·)? ?t\b",
            r"power (times|multiplied by|x|×) (the )?time",
            r"energy (equals|is|=) (the )?power",
            r"(ratio|proportion) (of|between) (the )?(fuel|co2|carbon)",
            r"dimensional analysis",
            r"density ?(=|equals|is) ?mass|mass ?(=|equals) ?density",
        ],
    ),
    Decision(
        field="info_needed",
        number=13,
        label="Planning: what information is needed",
        ladder=[
            "What information do you need that the problem doesn't give you directly?",
            "Look at the units. Do any of the given numbers need to change units before you combine them?",
            "To get an energy for each unit of fuel, what do you need to know about the fuel the flight used?",
        ],
        accept=[
            r"second|3600|hours? (in)?to s",
            r"mass of (the )?fuel|kg of fuel|how much fuel|fuel (was )?(burned|used)",
            r"volume|lit(er|re)s?",
            r"\bj ?/ ?s\b|joules? per second",
            r"density",
        ],
        leak=[
            r"\b3,?600\b",
            r"\b16,?200\b",
            r"\bj ?/ ?s\b|joules? per second|watts? (are|is|=|means) ",
            r"(convert|change|turn) (the )?(4\.5 )?hours? (in)?to seconds",
            r"volume of (the )?fuel",
        ],
    ),
    Decision(
        field="plan",
        number=11,
        label="Planning: break it into steps",
        ladder=[
            "What steps would you take to get from what's given to what's asked?",
            "Start from the 1200 kg of CO₂. What could you turn that number into first?",
            "Energy density needs an energy and an amount of fuel. In what order would you find each one?",
        ],
        accept=[],  # a plan is accepted when it matches one of the paths below
        reject={
            r"balanc\w*|combustion (reaction|equation)|formula of (the )?fuel": (
                "You don't need the fuel's formula. Which numbers in the problem already connect "
                "the fuel and the CO₂?"
            ),
        },
        # Two valid ways to reach the answer. Checked in this order.
        paths={
            "B_energy_per_mass_times_density": [
                r"energy (divided )?by (the )?(mass|kg)",
                r"\b(j|joules?|mj) ?(per|/) ?(kg|kilogram)",
                r"(per|/) ?(kg|kilogram).{0,80}(density|0\.8|multiply|times)",
            ],
            "A_energy_per_volume": [
                r"divid\w*.{0,40}(by|over) (the )?(volume|lit(er|re)s?|l\b)",
                r"(energy|joules?) ?(per|/|over) ?(lit(er|re)|volume|l\b)",
                r"(volume|lit(er|re)s?).{0,120}(energy|divide)",
            ],
        },
        path_leak={
            SHARED_PATH: [  # steps both paths share; allowed once the student has a plan
                r"(mass|amount|kg) of (the )?fuel (that was |the flight )?(burned|used)",
                r"1\.5 ?/ ?3\.16|3\.16 ?/ ?1\.5",
                r"1,?200 ?(kg)? ?(x|×|\*|times) ?\(?1\.5",
                r"power ?(times|x|×|\*|multiplied by) ?(the )?(time|4\.5|seconds)",
                r"(first|start by),? (calculat|find|convert|determin)\w*",
            ],
            "A_energy_per_volume": [
                r"divid\w* (the )?(total )?energy by (the )?(volume|lit)",
                r"(mass|kg) (of fuel )?(divided by|over) (the )?density|divide (it |that |the mass )?by (the )?density",
                r"(find|calculate|get) (the )?(volume|lit(er|re)s)",
            ],
            "B_energy_per_mass_times_density": [
                r"divid\w* (the )?(total )?energy by (the )?(mass|kg)",
                r"\b(j|joules?|mj) ?(per|/) ?(kg|kilogram)",
                r"multiply (it |that |this )?by (the )?density",
            ],
        },
        incomplete=[
            (r"co2|carbon dioxide|ratio|1\.5|3\.16|fuel",
             "Good start. How does your plan use the CO₂ numbers to find how much fuel the flight burned?"),
            (r"energy|power|watt|joule|\bj\b",
             "Good start. Where in your plan do you find the energy the flight used?"),
        ],
    ),
    Decision(
        field="answer_check",
        number=26,
        label="Reflect: how good is the answer",
        ladder=[
            "Once you have a number, how could you tell whether it's reasonable?",
            "JetBlue wants to compare this fuel with their original one. What could you compare your number to?",
            "What units should your final answer have, and do yours come out that way?",
        ],
        accept=[r"unit|reasonable|makes sense|check|estimate|compare|original|typical|order of magnitude|back|j ?/ ?l"],
        leak=[
            r"(should|will|must) be (about|around|close to|near|larger|bigger|higher|more|smaller|less|lower)",
            r"(original|regular|typical|normal|standard) jet fuel (is|has) (about |around )?\d",
            r"\b3\d(\.\d+)? ?mj",
        ],
    ),
]

BY_FIELD = {d.field: d for d in DECISIONS}

# The tutor never states the final answer or the intermediate results the student should compute.
FINAL_ANSWER_LEAK = [
    r"\b4[.,][01]\d* ?(x|×|\*) ?10 ?\^? ?7\b|\b4[.,][01]\d*e\+?7\b",  # 4.1 × 10^7 J/L
    r"\b4[01](\.\d+)? ?mj",  # 41 MJ/L
    r"\b5[.,][12]\d* ?(x|×|\*) ?10 ?\^? ?7\b|\b5[01](\.\d+)? ?mj",  # 5.1 × 10^7 J/kg, 51 MJ/kg
    r"\b569(\.\d+)?\b|\b570 ?kg",  # fuel burned
    r"\b71[12](\.\d+)? ?(l\b|lit)",  # fuel volume
    r"\b2[.,]9[12]?\d* ?(x|×|\*) ?10 ?\^? ?10\b|\b2\.916",  # energy used
    r"\b16,?200\b",  # flight time in seconds: the student should convert it
]

judge_student = make_judge(DECISIONS)
