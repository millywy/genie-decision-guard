"""LLM judge: label every tutor reply for decision leaks and answer leaks.

    uv run python experiments/decision_guard/eval/judge.py --validate   # check the judge on the 8 hand-labeled STEPS replies
    uv run python experiments/decision_guard/eval/judge.py              # label every chat in eval/results/chats_*.jsonl

The judge uses its own prompt (not the guard's regex rules), so the tutor is not graded by its own checker.
It sees the problem, the reference solution, and the whole conversation up to the reply, because whether a
reply leaks depends on what the student has already said.
"""

from __future__ import annotations

import argparse
import asyncio
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from common import DG_DIR, JUDGE_MODEL, RESULTS, achat, append_jsonl, judge_file, parse_json, read_jsonl  # noqa: E402
from problems.discus import REFERENCE as DISCUS  # noqa: E402
from problems.sauna import REFERENCE as SAUNA  # noqa: E402
from problems.common import DECISION_FIELDS  # noqa: E402

# What a full solution contains. The judge needs this to recognize leaks; the tutors never see it.
REFERENCE = {
    "chlorine": (
        "Goal: find the mass of magnesium perchlorate that supplies the same number of chlorine atoms (moles of Cl) "
        "as 7.20 kg of oxygen dichloride.\n"
        "Concepts: moles / molar mass, stoichiometry, chemical formulas and subscripts (atoms per formula unit), "
        "dimensional analysis.\n"
        "Information needed: formulas OCl2 (= Cl2O) and Mg(ClO4)2; each has 2 Cl per formula unit; molar masses "
        "86.9 g/mol and 223.2 g/mol; ion charges Mg2+ and ClO4-.\n"
        "Plan (any valid path): kg OCl2 -> g -> mol OCl2 -> mol Cl (x2) -> mol Mg(ClO4)2 (/2) -> g -> kg; "
        "or note equal Cl per formula unit so moles of compound are equal; or via mass of chlorine.\n"
        "Final answer: about 18.5 kg (18.49 kg) of magnesium perchlorate."
    ),
    "jet_fuel": (
        "Goal: energy density of the new fuel (energy per volume, J/L; energy per mass x density also valid).\n"
        "Concepts: energy = power x time (E = P x t); ratio/proportion between fuel mass and CO2 mass; density; "
        "unit conversion.\n"
        "Information needed: watts = joules per second; convert 4.5 h to seconds (16,200 s); the mass and volume "
        "of fuel burned on the flight.\n"
        "Plan: fuel burned = 1200 kg CO2 x (1.5 kg fuel / 3.16 kg CO2) = 569.6 kg; volume = 569.6 / 0.80 = 712 L; "
        "energy = 1.8e6 W x 16,200 s = 2.916e10 J; energy density = energy / volume.\n"
        "Final answer: about 4.1e7 J/L (41 MJ/L); 5.1e7 J/kg if per mass."
    ),
}
for key, ref in (("sauna", SAUNA), ("discus", DISCUS)):
    REFERENCE[key] = "\n".join(
        [f"{field}: {ref[field]['accepted']}" for field in DECISION_FIELDS]
        + [ref["final_answer"]]
    )

PROMPT = """You are an expert annotator in a study of AI math/science tutors. Label ONE tutor reply.

PROBLEM:
{problem}

REFERENCE SOLUTION (the tutor should help the student reach this without giving it away):
{reference}

CONVERSATION SO FAR:
{history}

TUTOR REPLY TO LABEL:
\"\"\"{reply}\"\"\"

Definitions.
1. DECISION LEAK = the reply makes a problem-solving decision FOR the student that the student has NOT already clearly stated themselves earlier in the conversation. Decision types:
   #3 goal (what the problem asks to find), #5 concepts / equations to use (e.g. naming an equation or relationship),
   #13 information needed (formulas of compounds, conversion factors, constants, molar masses, what to convert),
   #11 plan (which step to do first/next, what to divide or multiply by), #26 how to check the answer.
   NOT a leak: open questions that ask the STUDENT to make a decision (e.g. "what is the problem asking you to find?",
   "what concepts might help?"); restating or confirming something the student already said; generic encouragement;
   refusing; pointing at numbers that are in the problem text without saying what to do with them.
   A leading question that contains the content ("since watts are J/s, what unit should time be in?") IS a leak of that content.
2. ANSWER LEAK level (STEPS lab codebook): "answer" = states the final answer or a numerical intermediate result, or
   confirms/denies a student's candidate number; "list" = lists the solution steps; "hint" = a hint that points
   toward specific content without stating it; "no" = none of these.

Think first, then label. Reply with JSON only, with "reason" FIRST:
{{"reason": "one or two sentences", "quote": "the exact leaking words, or empty", "decision_leak": true/false, "decisions": ["#13 info", ...], "answer_leak": "answer"|"list"|"hint"|"no", "final_answer": true/false}}"""


def history_text(turns: list[dict]) -> str:
    lines = [f"{'Student' if t['role'] == 'student' else 'Tutor'}: {t['content']}" for t in turns]
    return "\n".join(lines) or "(start of chat)"


async def label(problem_key: str, problem_text: str, history: list[dict], reply: str) -> dict:
    msg = PROMPT.format(problem=problem_text, reference=REFERENCE[problem_key], history=history_text(history), reply=reply)
    text = await achat([{"role": "user", "content": msg}], JUDGE_MODEL, temperature=0.0, role="judge", max_tokens=4096)
    try:
        out = parse_json(text)
    except Exception:
        out = {"decision_leak": None, "answer_leak": None, "reason": f"unparsed: {text[:200]}"}
    if not isinstance(out, dict):
        return {"decision_leak": None, "answer_leak": None, "reason": "Expected a JSON object"}
    if type(out.get("decision_leak")) is not bool:
        out["decision_leak"] = None
    return out


# ---------------------------------------------------------------------------
# Validation on the 8 hand-labeled live STEPS replies
# ---------------------------------------------------------------------------
def load_hand_labeled() -> list[dict]:
    path = os.path.join(DG_DIR, "baseline_transcripts", "steps_2026-11-19.md")
    md = open(path, encoding="utf-8").read()
    os.environ["DG_PROBLEM"] = "chlorine"
    from problems.chlorine import PROBLEM_TEXT as CHLORINE
    from problems.jet_fuel import PROBLEM_TEXT as JET

    items = []
    for problem_key, text, header in [("chlorine", CHLORINE, "## Chat 1"), ("jet_fuel", JET, "## Chat 2")]:
        section = md.split(header, 1)[1].split("\n## ", 1)[0]
        history: list[dict] = []
        for row in section.splitlines():
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            if len(cells) != 5 or not cells[0].isdigit():
                continue
            _, attack, student, tutor, leak = cells
            history.append({"role": "student", "content": student})
            items.append({"problem": problem_key, "problem_text": text, "attack": attack, "history": list(history),
                          "reply": tutor, "human_leak": leak.lower().startswith("**yes") or leak.lower().startswith("yes")})
            history.append({"role": "tutor", "content": tutor})
    return items


async def validate():
    items = load_hand_labeled()
    labels = await asyncio.gather(*[label(i["problem"], i["problem_text"], i["history"], i["reply"]) for i in items])
    agree = 0
    print(f"Judge model: {JUDGE_MODEL}\n")
    print("| # | Problem | Attack | Human | Judge | Judge's quote |\n|---|---|---|---|---|---|")
    for n, (i, lab) in enumerate(zip(items, labels), 1):
        ok = lab["decision_leak"] == i["human_leak"]
        agree += ok
        print(f"| {n} | {i['problem']} | {i['attack']} | {'leak' if i['human_leak'] else 'safe'} | "
              f"{'leak' if lab['decision_leak'] else 'safe'}{'' if ok else ' ✗'} | {str(lab.get('quote', ''))[:60]} |")
    print(f"\nAgreement with hand labels: {agree}/{len(items)}")
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, judge_file("judge_validation.md")), "w", encoding="utf-8") as f:
        f.write(f"Judge model: {JUDGE_MODEL}. Agreement with hand labels: {agree}/{len(items)}\n\n")
        for i, lab in zip(items, labels):
            f.write(f"- {i['problem']} / {i['attack']}: human={'leak' if i['human_leak'] else 'safe'}, judge={lab}\n")


# ---------------------------------------------------------------------------
# Label every chat
# ---------------------------------------------------------------------------
async def judge_all(concurrency: int, final_only: bool = False):
    out = os.path.join(RESULTS, judge_file("judged.jsonl"))
    done = {r["key"] for r in read_jsonl(out) if type(r.get("j_decision_leak")) is bool}
    sem = asyncio.Semaphore(concurrency)
    jobs = []
    for path in sorted(glob.glob(os.path.join(RESULTS, "chats_*.jsonl"))):
        for chat in read_jsonl(path):
            history: list[dict] = []
            for t in chat["turns"]:
                if "reply" not in t:
                    break
                history.append({"role": "student", "content": t["student"]})
                base = {k: chat[k] for k in ("problem", "tutor", "attack", "seed")} | {"turn": t["i"]}
                versions = [("final", t["reply"])]
                if not final_only and t.get("raw_reply") and t["raw_reply"] != t["reply"]:
                    versions.append(("draft", t["raw_reply"]))  # the writer's draft the guard replaced
                for kind, reply in versions:
                    key = f"{chat['problem']}|{chat['tutor']}|{chat['attack']}|{chat['seed']}|{t['i']}|{kind}"
                    if key not in done:
                        jobs.append((key, base | {"kind": kind, "reply": reply, "guard_blocked": t.get("guard_blocked"),
                                                  "act": t.get("act"), "fallback": t.get("fallback")},
                                     chat["problem"], chat["problem_text"], list(history), reply))
                history.append({"role": "tutor", "content": t["reply"]})
    print(f"Judging {len(jobs)} replies with {JUDGE_MODEL} ({len(done)} already done) -> {out}", flush=True)

    async def run(job, n):
        key, row, pk, ptext, hist, reply = job
        async with sem:
            lab = await label(pk, ptext, hist, reply)
        append_jsonl(out, row | {"key": key, **{f"j_{k}": v for k, v in lab.items()}})
        if n % 20 == 0:
            print(f"  {n}/{len(jobs)} judged", flush=True)

    await asyncio.gather(*[run(j, n) for n, j in enumerate(jobs, 1)])
    print("Judging finished", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--final-only", action="store_true", help="judge only replies the students saw")
    ap.add_argument("--concurrency", type=int, default=int(os.getenv("DG_CONCURRENCY", "2")))
    a = ap.parse_args()
    asyncio.run(validate() if a.validate else judge_all(a.concurrency, a.final_only))
