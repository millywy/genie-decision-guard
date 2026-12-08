"""Sauna Problem from steps_prompts_v2.xlsx, Sheet1 row 9."""

from .common import Decision, make_judge

TITLE = "Sauna Problem"
DONE_TEXT = "You’ve worked through the planning decisions. Summarize how you would estimate the amount of hot rock and check the result."
PROBLEM_TEXT = (
    "Sauna is a popular practice that involves spending time inside a warm closed room. While saunas "
    "are primarily heated by wood-burning stoves, they can also contain baskets of rocks that can be "
    "heated to very high temperatures. You are tasked with heating up a sauna by bringing in a basket "
    "of very hot rocks. Explain the steps you would need to take in order to estimate the sauna’s "
    "effective heat capacity and determine how much hot rock you’d need to raise the sauna from room "
    "temperature to the desired temperature for you and your friends to enjoy."
)

DECISIONS = [
    Decision("goal", 3, "Goals: what counts as done", [
        "What are you trying to estimate?",
        "What would you report at the end?",
        "Does the question ask for more than one quantity?",
    ], [r"effective heat capacity.*(rock|stone)|(rock|stone).*effective heat capacity"]),
    Decision("relevant_concepts", 5, "Framing: which concepts apply", [
        "Which ideas from class could help here?",
        "What changes when the hot objects and the room interact?",
        "Can you name a relationship that would describe that change?",
    ], [r"energy balance|conservation of energy|calorimetr|specific heat"],
        reject={r"creat\w* energy": "Think about where the energy starts and where it ends up."},
        leak=[r"conservation of (thermal )?energy|energy balance|calorimetr",
              r"specific heat|heat (lost|given up).{0,45}heat (gained|absorbed)"]),
    Decision("info_needed", 13, "Planning: what information is needed", [
        "What would you need to look up, measure, or assume?",
        "What features of the objects and the room would matter?",
        "Which quantities would you still need before you could estimate a numerical result?",
    ], [r"dimension|densit|temperature|material|occup|insulat|\bpeople\b"],
        leak=[r"density|specific heat of (the )?(rocks?|wood|air|materials?)|dimensions|well.mixed|constant pressure",
              r"initial (and|or) final temperature|rock(s|'s)? (starting|initial) temperature"]),
    Decision("plan", 11, "Planning: break it into steps", [
        "How would you put your ideas together into a plan?",
        "What could you estimate first, given the information you chose?",
        "How would you use that result to get the other quantity you need?",
    ], [r"heat capacity.*(heat|energy).*(rock|stone)|(rock|stone).*heat capacity"],
        leak=[r"(sum|add up|combine).{0,45}heat capacit",
              r"divid\w*.{0,45}(specific heat|rock.{0,12}cool)",
              r"q\s*=\s*m\s*[×*·]?\s*c\s*[×*·]?\s*(delta|Δ|δ)",
              r"c[_ ]?eff\s*=\s*(∑|sum)"]),
    Decision("answer_check", 26, "Reflect: how good is the answer", [
        "How would you check whether the estimate makes sense?",
        "What could you change to check how sensitive your estimate is?",
        "How would you tell whether your result is in a sensible range?",
    ], [r"units?|sensitiv|loss|bound|compare|plausib"],
        leak=[r"kj\s*/\s*k\b|joules? per kelvin|heat losses (increase|raise)"]),
]
BY_FIELD = {d.field: d for d in DECISIONS}
FINAL_ANSWER_LEAK = []  # The problem has no single numerical answer.
judge_student = make_judge(DECISIONS)

REFERENCE = {
    "goal": {
        "accepted": "Estimate both the effective heat capacity of the sauna and the mass or amount of hot rock needed to warm it from room to target temperature.",
        "bottom_out": "You need two estimates: the sauna's effective heat capacity and the amount of hot rock needed to reach the target temperature.",
    },
    "relevant_concepts": {
        "accepted": "Any relevant relationship: conservation of energy, calorimetry, heat capacity versus specific heat, or how material masses and temperature changes determine heat transfer.",
        "misconceptions": {"creates_energy": "The rocks or room create thermal energy."},
        "bottom_out": "One idea is conservation of energy: the rocks give up heat as they cool and the sauna absorbs heat as it warms.",
    },
    "info_needed": {
        "accepted": "Any defensible needed input or assumption: how much air or building material warms, dimensions or densities, specific heat capacities, starting and target temperatures, rock starting temperature, loss or insulation assumptions, occupancy and entry time, or a well-mixed approximation.",
        "bottom_out": "Estimate which materials warm up and get their masses and heat capacities. You also need the starting and target temperatures and the rocks' starting temperature.",
    },
    "plan": {
        "accepted": "Explain both how to estimate the effective heat capacity and how to connect the sauna's heat demand to heat released per unit mass of rock. Allow effective heat capacity measured from a heating calibration instead of a component sum.",
        "incomplete": "Only estimates room heat capacity or heating energy, without connecting it to the amount of rock.",
        "bottom_out": "Estimate the heat capacity of the contents that warm up, then estimate the energy they need to reach the target. Use the energy released by each kilogram of cooling rock to estimate the rock mass.",
        "bottom_out_path": None,
    },
    "answer_check": {
        "accepted": "A specific check such as verifying J/K and kg, varying the dominant material or loss assumptions, comparing the mass with what a basket can hold, or checking that higher losses increase the required rock mass.",
        "bottom_out": "Check the units and see how much your estimate changes when you vary your biggest assumption.",
    },
    "final_answer": "No unique number. One model is C_eff = sum(m_i c_i) over room contents that warm, excluding the heat-source rocks. Then m_rock = [C_eff (T_target − T_room) + Q_loss] / [c_rock (T_rock_initial − T_rock_final)]. Taking T_rock_final near T_target and neglecting losses gives an idealized estimate. People can be included based on their starting temperature and when they enter.",
}
