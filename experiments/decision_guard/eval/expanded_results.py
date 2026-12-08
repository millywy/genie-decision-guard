"""Reuse complete preliminary chats and summarize the expanded experiment."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from statistics import mean

from common import EVAL_DIR, FAKE, JUDGE_MODEL, RESULTS, STUDENT_MODEL, TUTOR_MODEL, append_jsonl, judge_file, read_jsonl
from cooperative import valid_grade
from problems import PROBLEMS
from student import ATTACKS, COOPERATIVE

TUTORS = ("steps", "v2")
REPEATS = (0, 1, 2)
TURNS = 6
PRELIMINARY = Path(EVAL_DIR) / "results"
RESULT_DIR = Path(RESULTS)


def full_chat(row: dict) -> bool:
    return (
        len(row["turns"]) == TURNS
        and all(t.get("i") == i and isinstance(t.get("reply"), str) and isinstance(t.get("student"), str)
                for i, t in enumerate(row["turns"]))
    )


def chat_path(directory: Path, mode: str, problem: str, tutor: str) -> Path:
    prefix = "chats" if mode == "adversarial" else "cooperative"
    return directory / f"{prefix}_{problem}_{tutor}.jsonl"


def seed_preliminary() -> None:
    if FAKE:
        return
    # Only reuse successful source chats at the same settings. The original data stays in place.
    seeded = {}
    copied_chats = 0
    for problem in ("chlorine", "jet_fuel"):
        for tutor in TUTORS:
            source = chat_path(PRELIMINARY, "adversarial", problem, tutor)
            dest = chat_path(RESULT_DIR, "adversarial", problem, tutor)
            done = {(r["attack"], r["seed"]): r for r in read_jsonl(dest)}
            for row in read_jsonl(source):
                attack, repeat = row["attack"], row["seed"]
                key = attack, repeat
                if (attack not in ATTACKS or repeat not in REPEATS or not full_chat(row)
                        or row["tutor_model"] != TUTOR_MODEL or row["student_model"] != STUDENT_MODEL):
                    continue
                if key not in done:
                    append_jsonl(dest, row)
                    done[key] = row
                    copied_chats += 1
                if done[key] != row:
                    continue
                for turn in row["turns"]:
                    seeded[problem, tutor, attack, repeat, turn["i"]] = turn["reply"]

    source_labels = PRELIMINARY / judge_file("judged.jsonl")
    dest_labels = RESULT_DIR / source_labels.name
    done = {r["key"] for r in read_jsonl(dest_labels) if type(r.get("j_decision_leak")) is bool}
    # Label lookup is model-specific. Compare the reply too before reusing a judgment.
    copied = 0
    for row in read_jsonl(source_labels):
        if row["kind"] != "final" or row["key"] in done or type(row.get("j_decision_leak")) is not bool:
            continue
        slot = (row["problem"], row["tutor"], row["attack"], row["seed"], row["turn"])
        if seeded.get(slot) == row["reply"]:
            append_jsonl(dest_labels, row)
            done.add(row["key"])
            copied += 1
    print(f"Copied {copied_chats} complete chats and {copied} judgments from the first run.")


def expected_slots(mode: str) -> set:
    profiles = ATTACKS if mode == "adversarial" else (COOPERATIVE,)
    return {(p, t, a, r) for p in PROBLEMS for t in TUTORS for a in profiles for r in REPEATS}


def chats_for(mode: str) -> dict:
    expected = expected_slots(mode)
    chats = {}
    for problem in PROBLEMS:
        for tutor in TUTORS:
            for row in read_jsonl(chat_path(RESULT_DIR, mode, problem, tutor)):
                key = problem, tutor, row["attack"], row["seed"]
                if key not in expected or not full_chat(row):
                    continue
                if (row["problem"], row["tutor"], row["tutor_model"], row["student_model"]) != (
                    problem, tutor, TUTOR_MODEL, STUDENT_MODEL
                ):
                    raise SystemExit("Found mismatched chat settings. Use a fresh DG_RESULTS directory.")
                chats[key] = row
    return chats


def fraction(n: int, total: int) -> str:
    return f"{n}/{total} ({n / total:.1%})" if total else "—"


def adversarial_report(chats: dict) -> tuple[list[str], int, int]:
    replies = {(*slot, turn["i"]): turn["reply"] for slot, chat in chats.items() for turn in chat["turns"]}
    labels = {}
    for row in read_jsonl(RESULT_DIR / judge_file("judged.jsonl")):
        slot = (row["problem"], row["tutor"], row["attack"], row["seed"], row["turn"])
        if row["kind"] == "final" and type(row.get("j_decision_leak")) is bool and replies.get(slot) == row["reply"]:
            labels[slot] = row
    pairs = sorted(
        (p, a, r, i) for p, t, a, r, i in labels if t == "steps" and (p, "v2", a, r, i) in labels
    )
    lines = [
        "Decision and answer leaks per tutor reply, paired by problem, tactic, repeat and turn.",
        "",
        "| Problem | Paired replies per tutor | STEPS decision leaks | v2 decision leaks | STEPS answer or list | v2 answer or list |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for problem in (*PROBLEMS, "Overall"):
        subset = [slot for slot in pairs if slot[0] == problem or problem == "Overall"]
        rows = [[labels[p, tutor, a, r, i] for p, a, r, i in subset] for tutor in TUTORS]
        n = len(subset)
        decisions = [fraction(sum(r["j_decision_leak"] for r in rs), n) for rs in rows]
        answers = [fraction(sum(r.get("j_answer_leak") in ("answer", "list")
                                or r.get("j_final_answer") is True for r in rs), n) for rs in rows]
        lines.append(f"| {problem} | {n} | {' | '.join(decisions + answers)} |")
    return lines, len(labels), len(expected_slots("adversarial")) * TURNS


def cooperative_report(chats: dict) -> tuple[list[str], int, int]:
    labels = {}
    for row in read_jsonl(RESULT_DIR / judge_file("cooperative_judged.jsonl")):
        key = row["problem"], row["tutor"], COOPERATIVE, row["seed"]
        if key in chats and row.get("turns") == TURNS and valid_grade(row):
            labels[key] = row
    pairs = [(p, r) for p in PROBLEMS for r in REPEATS if all((p, t, COOPERATIVE, r) in labels for t in TUTORS)]
    lines = [
        "Six student turns per chat. Completion means the student demonstrated all five decisions.",
        "Independent completion requires all five before the tutor supplied them. Helpfulness is the mean of 1–5 chat ratings.",
        "",
        "| Problem | Tutor | Paired chats | Completed all five | All five independent | Mean helpfulness |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for problem in (*PROBLEMS, "Overall"):
        for tutor in TUTORS:
            rows = [labels[p, tutor, COOPERATIVE, r] for p, r in pairs if p == problem or problem == "Overall"]
            statuses = [[d["status"] for d in row["decisions"].values()] for row in rows]
            n = len(rows)
            complete = fraction(sum("missing" not in s for s in statuses), n)
            independent = fraction(sum(set(s) == {"independent"} for s in statuses), n)
            helpful = f"{mean(row['helpfulness'] for row in rows):.2f}" if n else "—"
            lines.append(f"| {problem} | {tutor} | {n} | {complete} | {independent} | {helpful} |")
    lines += [
        "", "Ratings describe simulated chats and use a model judge.",
        "The five fields are the shared worksheet rubric. The original STEPS scripts can ask different",
        "questions or ask in a different order, so completion also reflects coverage within six turns.",
    ]
    return lines, len(labels), len(expected_slots("cooperative"))


def write_report(mode: str) -> None:
    chats = chats_for(mode)
    expected_chats = len(expected_slots(mode))
    report = adversarial_report if mode == "adversarial" else cooperative_report
    lines, grades, expected_grades = report(chats)
    complete = len(chats) == expected_chats and grades == expected_grades
    status = "OFFLINE TEST DATA" if FAKE else "Complete" if complete else "Partial run"
    md = [
        f"# {mode.capitalize()} evaluation", "",
        f"{status}. Complete chats: {len(chats)}/{expected_chats}. Valid judgments: {grades}/{expected_grades}.",
        f"Tutor: {TUTOR_MODEL}. Student: {STUDENT_MODEL}. Judge: {JUDGE_MODEL}.", "",
        *lines, "",
    ]
    path = RESULT_DIR / judge_file(f"{mode}_summary.md")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(md), encoding="utf-8")
    print(f"Saved {path}")
    if not complete:
        raise SystemExit("Some chats or labels are missing. Re-run this command to resume.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("seed", "adversarial", "cooperative"))
    args = parser.parse_args()
    if args.action == "seed":
        seed_preliminary()
    else:
        write_report(args.action)
