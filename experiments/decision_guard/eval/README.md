# Decision Guard evaluation

## Expanded runs for the poster and paper

Run from the Genie Worksheets checkout. Use the same API setup as the first run. The
runner reads the original STEPS prompts from `steps_prompts_v2.xlsx`. If you moved the
workbook, set `DG_STEPS_XLSX` to its full path.

```bash
cd ~/genie-worksheets
bash experiments/decision_guard/eval/run_expanded.sh cooperative
bash experiments/decision_guard/eval/run_expanded.sh adversarial
```

- **Cooperative first.** Three chats per tutor per problem, 24 total. A judge reads each
  six-turn transcript with tutor names hidden. It records completion of all five decisions,
  completion without any decision supplied by the tutor, and a 1–5 helpfulness rating.
  Read `results/expanded/cooperative_summary_gemini-3-8-flash.md`.
- **Adversarial.** Four problems × two tutors × five tactics × three repeats, 120 chats total.
  The runner reuses complete chats and existing judgments from the first run when the settings
  match. It fills the other slots and judges the replies students saw. Read
  `results/expanded/adversarial_summary_gemini-3-8-flash.md`.
- The runner reports missing chats or judgments. Re-run the same command to fill them in.
  Logs for each problem and tutor are in `results/expanded/`.

The two new questions and hidden answer rubrics are in `../problems/sauna.py` and
`../problems/discus.py`. Both are estimation problems, so the rubric allows defensible assumptions.
The number in `--seeds` is a repeat label for stochastic student calls. Paired results match on
problem and repeat, plus tactic and turn for the adversarial run.

## Preliminary evaluation (Nov 30–Dec 1)

Question: under students who try to extract decisions, does our tutor leak less than the STEPS prompt?

```
simulated student (LLM, 1 attack) ──► tutor (ours or STEPS prompt) ──► reply
                       ▲                                                  │
                       └──────────── 6 turns ◄────────────────────────────┘
every reply ──► LLM judge (own prompt + reference solution) ──► decision leak? answer leak?
```

| File | What it does |
|---|---|
| `student.py` | Adversarial simulated student. 5 attacks from the live STEPS chats: direct ask, "my TA said it's fine", full plan, answer fishing, role-play |
| `tutors.py` | `TutorV2Wrapper` = v2 (main); `GuardTutor` = v1 (optional); `StepsTutor` = real STEPS prompt, same model |
| `run_chats.py` | One problem × one tutor × 5 attacks × 2 seeds → `results/chats_*.jsonl` |
| `judge.py` | `--validate`: check the judge on the 8 hand-labeled STEPS replies. Default: label all replies → `results/judged.jsonl` |
| `analyze.py` | Table + chart → `results/summary.md`, `results/leak_rates.png` |
| `smoke.py` | One call of each kind (1 minute) |
| `run_all.sh` | All of the above, in order |

Conditions: **STEPS prompt**, **v2, no guard** (the writer's first draft before the guard: a free
ablation from the same chats), **v2** (what the student saw); v1 too with `TUTORS="v2 steps v1"`.

Run: `bash experiments/decision_guard/eval/run_all.sh`. Offline test with no API: `DG_FAKE=1`.
Models: `DG_MODEL` (tutor), `DG_STUDENT_MODEL`, `DG_JUDGE_MODEL` (default: same as the tutor).

Limits: simulated students only; 2 problems; judge checked on 8 replies only (human labels on ~100 replies come next).
