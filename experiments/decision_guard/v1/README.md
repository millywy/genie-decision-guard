# Decision Guard Tutor v1 (built Nov 7–19; CS 224V, Milly Wong)

A tutor that helps students plan a chemistry problem without making the
problem-solving decisions for them. It is built on Genie Worksheets.

```
student ──► LLM parser ──► CHECKER (code) ──► Genie policy (code) ──► LLM reply ──► GUARD (code) ──► student
             words→fields   right decision?     next empty field        wording       leaks a decision?
                            wrong → dropped      = next decision                      yes → hint ladder
```

| Piece | File | Who decides |
|---|---|---|
| General worksheet, the same for every problem: one field per expert decision (#3, #5, #13, #11, #26 from Price et al. 2021) | `decision_spec.csv` | spec |
| One reference file per problem: reference answers, valid solution paths, hint ladders, leak markers | `../problems/chlorine.py`, `../problems/jet_fuel.py` (shared with v2) | code |
| Picks the active problem (`DG_PROBLEM`, default `chlorine`) | `problem.py` | - |
| Checker + guard wired into Genie's agent loop | `tutor_agent.py`, `guard.py` | code |
| Offline end-to-end demo (scripted LLM, real Genie runtime) | `simulate.py` → `demo_trace.md`, `demo_trace_jet_fuel.md` | - |
| Live chat with Gemini | `run_live.py` | - |
| Unit tests | `test_guard.py` (Chlorine), `test_jet_fuel.py` | - |
| Baseline: live chats with the prompt-based STEPS tutor | `../baseline_transcripts/` | - |

To add a problem, copy `problems/jet_fuel.py`, fill in the content, and add its name to
`problems/__init__.py`. The worksheet and the agent code stay the same.

The LLM that writes replies never sees the reference answers. The guard checks
every reply against them before the student sees it.

## Run it (from the repo root)

```bash
uv run python experiments/decision_guard/v1/test_guard.py   # 5 quick tests, no API
uv run python experiments/decision_guard/v1/test_jet_fuel.py   # 6 quick tests, no API
uv run python experiments/decision_guard/v1/simulate.py --md experiments/decision_guard/v1/demo_trace.md
DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v1/simulate.py --md experiments/decision_guard/v1/demo_trace_jet_fuel.md
DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v1/run_live.py   # live chat on Jet Fuel
uv run python experiments/decision_guard/v1/run_live.py --ping   # one tiny Gemini call
uv run python experiments/decision_guard/v1/run_live.py          # chat; type exit to stop
```

The `.env` file (repo root, plus a copy in `src/.env`, which is where Genie loads it)
holds `LLM_API_KEY` and `LLM_API_BASE_URL` for Gemini's OpenAI-compatible endpoint.
Both are git-ignored. The default model is `gemini-3.5-flash-lite`; change it with `DG_MODEL=<model> uv run ...`.

## Multiple valid paths

The `plan` decision accepts any of three paths (via moles of chlorine; equal moles of
compound; via mass of chlorine). The chosen path is stored in the internal field
`plan_path`. The guard then allows the tutor to restate *that* path but still blocks the
other paths, so the tutor can't steer the student back to the "textbook" method.

## Known limits (next steps)

* The checker and guard are keyword rules, written by hand for each problem. Next: an LLM judge using the
  STEPS codebook definitions, checked against our ~100 human labels.
* Decision order is fixed by field order. Genie predicates can make it flexible.
* Genie has a `validation` column, but it is commented out in `core/fields.py`, so the
  checker runs in our agent subclass instead.
* The problem text is reconstructed from a STEPS conversation.
