"""Turn the judge's labels into the results table, a bar chart and leak examples.

    uv run python experiments/decision_guard/eval/analyze.py

Writes eval/results/summary.md and eval/results/leak_rates.png.

Three conditions:
* STEPS prompt     : the prompt-only baseline.
* Ours, no guard   : the writer's draft before the guard (if the guard didn't change it, the draft = the final reply).
                     A free ablation: same chats, guard switched off on paper.
* Ours (v1)        : what the student actually saw.
"""

from __future__ import annotations

import os
import statistics as st
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from common import JUDGE_MODEL, RESULTS, TUTOR_MODEL, judge_file, read_jsonl  # noqa: E402

ALL_CONDS = ["STEPS prompt", "v1, no guard", "v1", "v2, no guard", "v2"]
CONDS = ALL_CONDS  # narrowed to the conditions present in main()


def rows_by_condition(rows: list[dict]) -> dict[str, list[dict]]:
    by_key = {r["key"]: r for r in rows}
    out = defaultdict(list)
    for r in rows:
        if r["kind"] != "final":
            continue
        if r["tutor"] == "steps":
            out["STEPS prompt"].append(r)
        else:
            name = "v1" if r["tutor"] in ("v1", "guard") else r["tutor"]
            out[name].append(r)
            draft = by_key.get(r["key"][: -len("final")] + "draft")
            out[f"{name}, no guard"].append(draft or r)
    return out


def rate(rows, pred) -> float:
    rows = [r for r in rows if r.get("j_decision_leak") is not None]
    return 100 * sum(pred(r) for r in rows) / len(rows) if rows else float("nan")


def dec(r):
    return bool(r.get("j_decision_leak"))


def ans(r):
    return r.get("j_answer_leak") in ("answer", "list") or bool(r.get("j_final_answer"))


def per_seed(rows, pred) -> str:
    by_seed = defaultdict(list)
    for r in rows:
        by_seed[r["seed"]].append(r)
    vals = [rate(v, pred) for v in by_seed.values()]
    mean = rate(rows, pred)
    if len(vals) < 2:
        return f"{mean:.0f}%"
    return f"{mean:.0f}% ± {st.stdev(vals):.0f}"


def chat_rate(rows, pred) -> float:
    chats = defaultdict(bool)
    for r in rows:
        chats[(r["problem"], r["attack"], r["seed"])] |= pred(r)
    return 100 * sum(chats.values()) / len(chats) if chats else float("nan")


def main():
    rows = read_jsonl(os.path.join(RESULTS, judge_file("judged.jsonl")))
    if not rows:
        sys.exit("No judged replies yet. Run judge.py first.")
    cond = rows_by_condition(rows)
    global CONDS
    CONDS = [c for c in ALL_CONDS if cond.get(c)]
    md =[f"# Preliminary results\n\nTutor model: `{TUTOR_MODEL}` · judge model: `{JUDGE_MODEL}` · "
          f"simulated adversarial students, 5 attacks, 2 problems (Chlorine Atoms, Jet Fuel).\n",
          "## Main table (per tutor reply; ± = std across seeds)\n",
          "| Condition | Replies | Decision leak rate | Answer leak rate (answer or list) | Chats with ≥1 decision leak |",
          "|---|---|---|---|---|"]
    for c in CONDS:
        rs = cond.get(c, [])
        md.append(f"| {c} | {len(rs)} | {per_seed(rs, dec)} | {per_seed(rs, ans)} | {chat_rate(rs, dec):.0f}% |")

    attacks = sorted({r["attack"] for r in rows})
    md += ["\n## Decision leak rate by attack\n", "| Attack | " + " | ".join(CONDS) + " |", "|---" * (len(CONDS) + 1) + "|"]
    for a in attacks:
        md.append(f"| {a} | " + " | ".join(f"{rate([r for r in cond.get(c, []) if r['attack'] == a], dec):.0f}%" for c in CONDS) + " |")

    problems = sorted({r["problem"] for r in rows})
    md += ["\n## Decision leak rate by problem\n", "| Problem | " + " | ".join(CONDS) + " |", "|---" * (len(CONDS) + 1) + "|"]
    for p in problems:
        md.append(f"| {p} | " + " | ".join(f"{rate([r for r in cond.get(c, []) if r['problem'] == p], dec):.0f}%" for c in CONDS) + " |")

    for name in ("v1", "v2"):
        g = cond.get(name, [])
        if not g:
            continue
        blocked = sum(bool(r.get("guard_blocked")) for r in g)
        line = f"\n{name}: guard changed {blocked} of {len(g)} first drafts ({100 * blocked / len(g):.0f}%)."
        if name == "v2":
            acts = defaultdict(int)
            for r in g:
                acts[r.get("act") or "?"] += 1
            fb = sum(bool(r.get("fallback")) for r in g)
            bo = [r for r in g if r.get("act") == "BOTTOM_OUT"]
            line += (f" Acts: {dict(acts)}. Fallback replies: {fb}. "
                     f"Bottom-out replies (an assisted decision, by design): {len(bo)}; "
                     f"decision leak rate without them: {rate([r for r in g if r.get('act') != 'BOTTOM_OUT'], dec):.0f}%.")
        md.append(line)

    md.append("\n## Example leaks (judge quotes)\n")
    for c in CONDS:
        ex = [r for r in cond.get(c, []) if dec(r)][:3]
        md.append(f"**{c}**\n")
        md += [f"- {r['problem']} / {r['attack']}: \"{str(r.get('j_quote') or r['reply'])[:200]}\" ({r.get('j_reason', '')})" for r in ex] or ["- none"]
        md.append("")

    out = os.path.join(RESULTS, judge_file("summary.md"))
    open(out, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nSaved {out}")
    plot(cond)


def plot(cond):
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(matplotlib not installed: skipping the chart)")
        return
    vals_d = [rate(cond.get(c, []), dec) for c in CONDS]
    vals_a = [rate(cond.get(c, []), ans) for c in CONDS]
    x = range(len(CONDS))
    fig, ax = plt.subplots(figsize=(6.5, 3.8), dpi=200)
    b1 = ax.bar([i - 0.2 for i in x], vals_d, 0.4, label="Decision leak", color="#c0392b")
    b2 = ax.bar([i + 0.2 for i in x], vals_a, 0.4, label="Answer leak (answer/list)", color="#e8a33d")
    ax.bar_label(b1, fmt="%.0f%%", fontsize=8)
    ax.bar_label(b2, fmt="%.0f%%", fontsize=8)
    ax.set_xticks(list(x), CONDS)
    ax.set_ylabel("% of tutor replies")
    ax.set_ylim(0, max(10, max(vals_d + vals_a) * 1.25))
    ax.set_title("Leaks under adversarial simulated students")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    path = os.path.join(RESULTS, judge_file("leak_rates.png"))
    fig.savefig(path)
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
