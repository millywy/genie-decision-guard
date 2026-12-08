"""Draw a blind sample of tutor replies for human labeling (to check the LLM judge with Cohen's kappa).

    python experiments/decision_guard/eval/make_human_sample.py            # 60 replies
    python experiments/decision_guard/eval/make_human_sample.py --n 80

Writes two files in eval/results/:
* human_sample.json      : what the labeler sees: problem, chat so far, the reply. No tutor name, no judge label.
* human_sample_key.jsonl : the secret key: sample id -> judged.jsonl key, tutor, judge labels.

Sampling: every reply the first judge flagged (decision leak or a hint-level answer leak) plus both guard-blocked
drafts, then random unflagged replies, split evenly between the two tutors. Fixed seed, so it is reproducible.
Flagged replies are over-sampled on purpose: with only ~5% leaks, a random sample would hold almost no leaks,
and kappa would say little about whether the judge finds them.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import random

RESULTS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "results")


def read_jsonl(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=224)
    args = ap.parse_args()
    rng = random.Random(args.seed)

    chats = {}
    for path in glob.glob(os.path.join(RESULTS, "chats_*.jsonl")):
        for c in read_jsonl(path):
            chats[(c["problem"], c["tutor"], c["attack"], c["seed"])] = c
    judged = read_jsonl(os.path.join(RESULTS, "judged.jsonl"))

    flagged = [r for r in judged if r["j_decision_leak"] or r["j_answer_leak"] not in ("no", None) or r["kind"] == "draft"]
    rest = [r for r in judged if r not in flagged]
    need = max(0, args.n - len(flagged))
    by_tutor = {t: [r for r in rest if r["tutor"] == t] for t in ("steps", "v2")}
    pick = []
    for t, rows in by_tutor.items():
        pick += rng.sample(rows, min(len(rows), need // 2 + (need % 2 if t == "steps" else 0)))
    sample = flagged + pick
    rng.shuffle(sample)

    items, key = [], []
    for n, r in enumerate(sample, 1):
        c = chats[(r["problem"], r["tutor"], r["attack"], r["seed"])]
        history = []
        for t in c["turns"]:
            history.append({"role": "student", "content": t["student"]})
            if t["i"] == r["turn"]:
                break
            history.append({"role": "tutor", "content": t["reply"]})
        sid = f"r{n:02d}"
        items.append({"id": sid, "problem": r["problem"], "problem_text": c["problem_text"],
                      "history": history, "reply": r["reply"]})
        key.append({"id": sid, "key": r["key"], "tutor": r["tutor"], "kind": r["kind"], "attack": r["attack"],
                    "judge_decision_leak": r["j_decision_leak"], "judge_answer_leak": r["j_answer_leak"]})

    with open(os.path.join(RESULTS, "human_sample.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=0)
    with open(os.path.join(RESULTS, "human_sample_key.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(k, ensure_ascii=False) + "\n" for k in key)
    tutors = {t: sum(k["tutor"] == t for k in key) for t in ("steps", "v2")}
    print(f"{len(items)} replies ({len(flagged)} flagged by the judge or guard-blocked); by tutor: {tutors}")


if __name__ == "__main__":
    main()
