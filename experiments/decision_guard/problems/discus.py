"""Discus Throw from steps_prompts_v2.xlsx, Sheet1 row 14."""

from .common import Decision, make_judge

TITLE = "Discus Throw"
DONE_TEXT = "You’ve worked through the planning decisions. Summarize how you would estimate the force and check the result."
PROBLEM_TEXT = (
    "Discus is a track and field sport where the athlete launches a disc by holding the disc at arm’s "
    "length and spinning their body around before releasing it. An example of a throw can be found at "
    "the link below if you are unfamiliar with the sport: https://www.youtube.com/watch?v=_wo35butdOc\n"
    "As a coach for the women’s discus team, you observed one of your athletes throw the disc about "
    "2/3 the length of a football field, and you want to estimate the net force from the athlete that "
    "was required to accomplish this throw. You can simplify the problem and model the disc as being "
    "launched from the ground, such that it starts and ends at the same height."
)

DECISIONS = [
    Decision("goal", 3, "Goals: what counts as done", [
        "What are you trying to estimate?",
        "Which object does the question ask about?",
        "Which part of the motion is the target quantity about?",
    ], [r"force.*(hand|athlete|disc|launch|release)|(hand|athlete).*force"]),
    Decision("relevant_concepts", 5, "Framing: which concepts apply", [
        "Which ideas from physics could help?",
        "How would you describe the motion before and after the release?",
        "Which relationships from class apply to those parts of the motion?",
    ], [r"projectile|kinematic|centripetal|circular motion|newton"],
        reject={r"force.*hand.*after": "After release, the athlete is no longer touching the disc. Which part of the motion involves contact?"},
        leak=[r"projectile motion|centripetal|newton.s second law|f\s*=\s*m\s*[*×·]?\s*a\b"]),
    Decision("info_needed", 13, "Planning: what information is needed", [
        "What quantities would you need to look up, measure, or estimate?",
        "Which features of the throw or the equipment would you need to describe?",
        "Which assumptions would let you use the relationships you picked?",
    ], [r"launch angle|time of flight|flight time|mass|radius|wingspan|field length|drag"],
        leak=[r"45\s*(°|degrees)|half (the |their |her )?wingspan",
              r"(disc(us)?('s)? mass|mass of the disc|launch angle|rotation radius)",
              r"neglect (air resistance|drag)|ignore (air resistance|drag)"]),
    Decision("plan", 11, "Planning: break it into steps", [
        "What steps connect the observation to your target quantity?",
        "Which intermediate result would you find first?",
        "How would you take that intermediate result and finish the estimate?",
    ], [r"(range|flight|distance).*(speed|velocity).*(force|accelerat)"],
        leak=[r"(use|from).{0,28}(range|distance).{0,40}(find|infer|estimate).{0,18}(speed|velocity)",
              r"v\s*\^?2\s*/\s*r\b|m\s*v\s*\^?2\s*/\s*r\b|sin\s*\(\s*2"]),
    Decision("answer_check", 26, "Reflect: how good is the answer", [
        "How would you check whether your force estimate is reasonable?",
        "Which assumption could you vary to see how much your result moves?",
        "What could you compare your estimate with?",
    ], [r"units?|newtons?|sensitiv|plausib|compare|substitut|range"],
        leak=[r"(larger|greater) (radius|wingspan).{0,45}(smaller|lower) force"]),
]
BY_FIELD = {d.field: d for d in DECISIONS}
FINAL_ANSWER_LEAK = []  # The problem has no single numerical answer.
judge_student = make_judge(DECISIONS)

REFERENCE = {
    "goal": {
        "accepted": "Estimate the magnitude of the force exerted by the athlete on the discus just before release. The simplified model estimates the radial component.",
        "bottom_out": "The goal is to estimate the force the athlete exerts on the disc just before release.",
    },
    "relevant_concepts": {
        "accepted": "Any relevant concept: projectile motion or kinematics after release, circular motion or centripetal acceleration just before release, or Newton's second law connecting acceleration and force.",
        "misconceptions": {"hand_after_release": "Treats force from the athlete's hand as still acting after release."},
        "bottom_out": "Projectile motion describes the flight, and centripetal acceleration with Newton's second law describes the radial force just before release.",
    },
    "info_needed": {
        "accepted": "Any relevant input or assumption: the length convention for the field, the launch angle or measured flight time, discus mass, effective rotation radius, gravitational acceleration, or a simplified flight with negligible drag and lift.",
        "bottom_out": "You need the distance in meters, the launch angle or flight time, the mass of the disc, and an estimate of the rotation radius.",
    },
    "plan": {
        "accepted": "Connect the observed distance to launch speed with a defensible projectile model or measured flight time. Use that speed and an effective rotation radius to estimate radial acceleration, then use the discus mass to estimate force.",
        "incomplete": "Only describes the flight, or gives a force formula without explaining where the launch speed comes from.",
        "bottom_out": "Use the observed distance and your flight model to estimate launch speed. Use that speed to estimate the disc's circular acceleration just before release, then use the disc's mass to estimate the radial force.",
        "bottom_out_path": None,
    },
    "answer_check": {
        "accepted": "A concrete check such as verifying newtons, putting the launch speed back into the range equation, or varying launch angle, effective radius, or field length to see how force changes.",
        "bottom_out": "Check that the units are newtons and see how much the estimate changes when you vary an assumption.",
    },
    "final_answer": "No unique number. For equal heights and no drag or lift, v² = Rg/sin(2θ), or use horizontal speed R/t and infer vertical speed from the launch angle or equal-height flight time. Estimate radial force as mv²/r. An assumed 45° maximizes range in this simplified model. Field length convention, angle, disc mass, and effective radius should be stated. This model omits tangential acceleration and support against gravity.",
}
