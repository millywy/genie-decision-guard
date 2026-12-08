# Decision Guard Tutor v2 (built Nov 30; design in `DESIGN.md`)

```
student
  → 1 PARSER  (LLM, Genie)    words → worksheet fields. Copies; never judges. No reference.
  → 2 CHECKER (LLM)           reads the reference → label only (correct / incomplete / misconception / incorrect)
                              correct → worksheet; wrong → last_wrong_answer, hint_level + 1
  → 3 POLICY  (code)          ASK next empty field (Genie) · HINT after a wrong answer or "just tell me"
                              · BOTTOM_OUT after 3 hints (gives that one decision; marked given_by_tutor)
  → 4 WRITER  (LLM)           no reference, no problem text; words the act; addresses the wrong answer
  → 5 GUARD   (regex + LLM)   leak → writer rewrites (max 2, told only the decision number) → else pre-written reply
  → student
```

| File | What it is |
|---|---|
| `tutor_v2.py` | **The v2 agent** (`TutorV2`, a Genie `Agent` subclass): all 5 steps in `generate_next_turn` |
| `prompts_v2.py` | Checker, writer and guard prompts (the parser prompt comes from Genie + the CSV) |
| `reference_v2.py` | Hidden reference in plain language, for the LLM checker and guard; bottom-out texts |
| `decision_spec_v2.csv` | Worksheet: 5 decisions + internal `plan_path`, `hint_level`, `last_wrong_field`, `last_wrong_answer`, `given_by_tutor` |
| `llm_v2.py` | One LLM-call helper (can be faked in tests) |
| `test_v2.py` | 7 offline tests: wrong answer stored, writer never sees the reference, rewrite then fallback, regex catches numbers, bottom-out after 3, help requests |
| `run_live_v2.py` | Chat with v2 yourself; prints every step; saves `live_trace_v2_<problem>.md` |

Shared with v1: `../problems/` (problem text, hint ladders, misconception feedback, regex markers).

```bash
uv run python experiments/decision_guard/v2/test_v2.py                       # no API
DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v2/test_v2.py
DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v2/run_live_v2.py   # live chat
```

Differences from DESIGN.md: the guard's regex layer uses all of v1's markers (not only numbers), so it is
stricter; the policy uses Genie's AskField for ASK, and our code for HINT / BOTTOM_OUT.
