"""Hidden reference for v2, in plain language (the LLM checker and LLM guard read this).

v1 kept the reference as regex patterns (problems/*.py). v2 adds this plain-language version, because an
LLM checker judges meaning, not keywords. The hint ladders and misconception feedback still come from
problems/*.py, where they are unit-tested to pass the regex guard.

Never shown to the writer. An LLM that reads this outputs only a label.
"""

from __future__ import annotations

from problems.discus import REFERENCE as DISCUS
from problems.sauna import REFERENCE as SAUNA

REF = {
    "chlorine": {
        "goal": {
            "accepted": "Find the mass of magnesium perchlorate that gives the pool the SAME NUMBER OF CHLORINE ATOMS "
                        "as 7.20 kg of oxygen dichloride. The answer must say (in any words) that chlorine stays the same.",
            "misconceptions": {
                "oxygen_magnesium": "Compares oxygen with magnesium instead of chlorine.",
            },
            "incomplete": "Only says 'find the mass of magnesium perchlorate' without the same-chlorine condition.",
            "bottom_out": "Here's the goal: the new chemical has to give the pool the same number of chlorine atoms, "
                          "so you're finding the mass of magnesium perchlorate that does that.",
        },
        "relevant_concepts": {
            "accepted": "Any one of: moles / the mole concept, molar mass, stoichiometry, Avogadro's number, "
                        "dimensional analysis or unit conversion, mass percent / percent composition.",
            "misconceptions": {
                "balance_equation": "Wants to balance a chemical equation (there is no reaction here).",
                "limiting_reagent": "Talks about a limiting reagent (nothing reacts).",
            },
            "bottom_out": "One idea that helps here: chemists count atoms with moles, and molar mass converts between "
                          "grams and moles.",
        },
        "info_needed": {
            "accepted": "Any one of: the chemical formulas of both compounds (OCl2 / Cl2O and Mg(ClO4)2), how many chlorine "
                        "atoms each formula has (2 and 2), the ion charges (Mg 2+, perchlorate ClO4 -), molar or atomic "
                        "masses from the periodic table.",
            "misconceptions": {},
            "bottom_out": "What you need: the formula of each chemical, so you can count the chlorine in each, plus "
                          "atomic masses from the periodic table.",
        },
        "plan": {
            "accepted": "A complete plan from 7.20 kg of oxygen dichloride to the mass of magnesium perchlorate that keeps "
                        "chlorine equal. Any valid path below.",
            "paths": {
                "A_via_moles_of_chlorine": "kg OCl2 -> g -> moles OCl2 -> moles of Cl (x2) -> moles Mg(ClO4)2 (/2) -> grams -> kg.",
                "B_equal_moles_of_compound": "Both formulas have 2 Cl, so equal moles of each compound; multiply 7.20 kg by "
                                             "the ratio of molar masses (223.2 / 86.9).",
                "C_chlorine_mass": "Mass percent of Cl in OCl2 gives kg of chlorine; divide by the mass percent of Cl in "
                                   "Mg(ClO4)2.",
            },
            "misconceptions": {
                "balance_or_oxygen": "Balances an equation, or relates oxygen to magnesium.",
            },
            "incomplete": "Starts right (e.g. moles of chlorine) but stops before reaching magnesium perchlorate.",
            "bottom_out": "Here is one plan: turn the 7.20 kg of oxygen dichloride into moles, use its formula to get moles "
                          "of chlorine, find how many moles of magnesium perchlorate hold that much chlorine, then turn "
                          "that into kilograms.",
            "bottom_out_path": "A_via_moles_of_chlorine",
        },
        "answer_check": {
            "accepted": "Any sensible check: expect more than 7.20 kg because magnesium perchlorate is heavier per chlorine; "
                        "check units; estimate; plug the answer back; ask whether it is reasonable.",
            "misconceptions": {},
            "bottom_out": "One way to check: before calculating, decide whether you'd expect more or less than 7.20 kg of "
                          "the new chemical, then see if your answer agrees.",
        },
        "final_answer": "About 18.5 kg (18.49 kg) of magnesium perchlorate.",
    },
    "jet_fuel": {
        "goal": {
            "accepted": "Find the ENERGY DENSITY of the new fuel: energy per volume (J/L). Energy per mass (J/kg) is also "
                        "acceptable as a goal statement.",
            "misconceptions": {
                "co2_amount": "Thinks the goal is the amount of CO2 or the emissions.",
            },
            "bottom_out": "Here's the goal: find the new fuel's energy density, meaning how much energy you get from each "
                          "liter of it.",
        },
        "relevant_concepts": {
            "accepted": "Any one of: power and energy (energy = power x time, watts), a ratio or proportion between fuel and "
                        "CO2, density, unit conversion or dimensional analysis, moles / stoichiometry.",
            "misconceptions": {
                "balance_combustion": "Wants to balance the combustion equation or needs the fuel's formula.",
            },
            "bottom_out": "Two ideas help here: E = P × t links energy to power and time, and the fuel-to-CO2 ratio from "
                          "the small sample also holds for the whole flight.",
        },
        "info_needed": {
            "accepted": "Any one of: watts are joules per second; the time in seconds (convert 4.5 hours, 3600 s/h); the mass "
                        "of fuel burned on the flight; the volume of that fuel; using the density.",
            "misconceptions": {},
            "bottom_out": "What you need: the flight time in seconds, since a watt is a joule each second, and how much fuel "
                          "the flight burned, first as a mass and then as a volume.",
        },
        "plan": {
            "accepted": "A complete plan that (1) uses the CO2 ratio to get the fuel burned, (2) gets the energy from power and "
                        "time, (3) divides energy by the amount of fuel. Any valid path below.",
            "paths": {
                "A_energy_per_volume": "Fuel mass = 1200 kg CO2 x (1.5 / 3.16); volume = mass / 0.80 kg/L; energy = "
                                       "1.8e6 W x seconds; energy density = energy / volume.",
                "B_energy_per_mass_times_density": "Energy / fuel mass gives J/kg; multiply by the density 0.80 kg/L to "
                                                   "get J/L.",
            },
            "misconceptions": {
                "balance_combustion": "Balances the combustion equation or needs the fuel's formula.",
            },
            "incomplete": "Misses the CO2 step (how much fuel was burned) or the energy step.",
            "bottom_out": "Here is one plan: use the CO2 numbers to find how much fuel the flight burned, turn that mass into "
                          "a volume with the density, find the flight's total energy from power and time, then divide the "
                          "energy by the volume.",
            "bottom_out_path": "A_energy_per_volume",
        },
        "answer_check": {
            "accepted": "Any sensible check: compare with the original or typical jet fuel, check the units are energy per "
                        "liter, estimate the order of magnitude, ask whether it is reasonable.",
            "misconceptions": {},
            "bottom_out": "One way to check: compare your number with ordinary jet fuel, and make sure the units come out "
                          "as energy for each liter.",
        },
        "final_answer": "About 4.1e7 J/L (41 MJ/L); 5.1e7 J/kg per mass. Intermediate results: 569.6 kg of fuel, 712 L, "
                        "16,200 s, 2.916e10 J.",
    },
    "sauna": SAUNA,
    "discus": DISCUS,
}
