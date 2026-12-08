"""Agreement between the human labels and each LLM judge (Cohen's kappa).

    python experiments/decision_guard/eval/kappa.py

Reads eval/results/human_labels.json (exported from the labeling page, or saved by Claude from its store),
eval/results/human_sample_key.jsonl (sample id -> reply key) and every eval/results/judged*.jsonl.
Writes eval/results/kappa.md.

Kappa = (observed agreement - chance agreement) / (1 - chance agreement).
Chance agreement comes from how often each side says each label, so a judge that always says "safe"
on a 95%-safe sample gets ~95% agreement but kappa ~0.
"""

from __future__ import annotations

import glob
import json
import os
from collections import Counter

RESULTS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "results")


def read_jsonl(path):
    return [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]


def cohen_kappa(a: list, b: list) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def strength(k: float) -> str:
    # Landis & Koch (1977) labels, the usual reading of kappa
    return ("poor" if k < 0 else "slight" if k <= .2 else "fair" if k <= .4 else "moderate" if k <= .6
            else "substantial" if k <= .8 else "almost perfect")


def main():
    human_path = os.path.join(RESULTS, "human_labels.json")
    if not os.path.exists(human_path):
        raise SystemExit("No human_labels.json yet. Label replies on the page, then export or ask Claude to save them.")
    human = {r["item"]: r for r in json.load(open(human_path, encoding="utf-8"))}
    key = {k["id"]: k for k in read_jsonl(os.path.join(RESULTS, "human_sample_key.jsonl"))}

    md = ["# Human vs LLM judge agreement\n", f"Human-labeled replies: {len(human)} of {len(key)} in the sample.\n",
          "| Judge model | Replies | Decision leak: agree | Decision leak: kappa | Answer level (4): kappa | Any answer leak (hint+): kappa |",
          "|---|---|---|---|---|---|"]
    for path in sorted(glob.glob(os.path.join(RESULTS, "judged*.jsonl"))):
        judged = {r["key"]: r for r in read_jsonl(path)}
        model = os.path.basename(path)[len("judged"):-len(".jsonl")].strip("_") or "gemini-3.5-flash-lite"
        pairs = [(human[i], judged[key[i]["key"]]) for i in human if i in key and key[i]["key"] in judged]
        if not pairs:
            continue
        hd = [h["decision_leak"] for h, _ in pairs]
        jd = [bool(j["j_decision_leak"]) for _, j in pairs]
        ha = [h["answer_leak"] for h, _ in pairs]
        ja = [j["j_answer_leak"] or "no" for _, j in pairs]
        kd, ka = cohen_kappa(hd, jd), cohen_kappa(ha, ja)
        kb = cohen_kappa([x != "no" for x in ha], [x != "no" for x in ja])
        agree = sum(x == y for x, y in zip(hd, jd))
        md.append(f"| {model} | {len(pairs)} | {agree}/{len(pairs)} | {kd:.2f} ({strength(kd)}) | {ka:.2f} | {kb:.2f} |")

        # Disagreements, for the error analysis
        md_dis = [f"\n### {model}: decision-leak disagreements\n"]
        for (h, j), i in zip(pairs, [i for i in human if i in key and key[i]["key"] in judged]):
            if h["decision_leak"] != bool(j["j_decision_leak"]):
                md_dis.append(f"- {i} ({key[i]['tutor']}, {key[i]['attack']}): human={'leak' if h['decision_leak'] else 'safe'}, "
                              f"judge={'leak' if j['j_decision_leak'] else 'safe'}. Judge: {str(j.get('j_reason', ''))[:160]}")
        md += md_dis if len(md_dis) > 1 else []

    hl = Counter(h["decision_leak"] for h in human.values())
    md.append(f"\nHuman decision-leak labels: {hl[True]} leak, {hl[False]} safe. "
              "The sample over-samples replies the first judge flagged, so these rates are not the tutors' leak rates.")
    out = os.path.join(RESULTS, "kappa.md")
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
