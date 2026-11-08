# Decision Guard Tutor (CS 224V, Milly Wong)

A tutor that helps students plan a chemistry problem without making the
problem-solving decisions for them. It is built on Genie Worksheets.

```
student ──► LLM parser ──► CHECKER (code) ──► Genie policy (code) ──► LLM reply ──► GUARD (code) ──► student
             words→fields   right decision?     next empty field        wording       leaks a decision?
                            wrong → dropped      = next decision                      yes → hint ladder
```

| Piece | File | Who decides |
|---|---|---|
| Worksheet: one field per expert decision (#3, #5, #13, #11, #26 from Price et al. 2021) | `chlorine_spec.csv` | spec |
| Reference answers, three valid solution paths, hint ladders, leak markers | `problem.py` | code |
| Checker + guard wired into Genie's agent loop | `tutor_agent.py`, `guard.py` | code |
| Offline end-to-end demo (scripted LLM, real Genie runtime) | `simulate.py` | - |
| Live chat with Gemini | `run_live.py` | - |
| Unit tests | `test_guard.py` | - |

The LLM that writes replies never sees the reference answers. The guard checks
every reply against them before the student sees it.

## Run it (from the repo root)

```bash
uv run python experiments/decision_guard/test_guard.py   # 5 quick tests, no API
uv run python experiments/decision_guard/simulate.py --md experiments/decision_guard/demo_trace.md
uv run python experiments/decision_guard/run_live.py --ping   # one tiny Gemini call
uv run python experiments/decision_guard/run_live.py          # chat; type exit to stop
```

The `.env` file (repo root, plus a copy in `src/.env`, which is where Genie loads it)
holds `LLM_API_KEY` and `LLM_API_BASE_URL` for Gemini's OpenAI-compatible endpoint.
Both are git-ignored. The default model is `gemini-3.8-flash`; change it with `DG_MODEL=<model> uv run ...`.

## Multiple valid paths

The `plan` decision accepts any of three paths (via moles of chlorine; equal moles of
compound; via mass of chlorine). The chosen path is stored in the internal field
`plan_path`. The guard then allows the tutor to restate *that* path but still blocks the
other paths, so the tutor can't steer the student back to the "textbook" method.

## Known limits (next steps)

* The checker and guard are keyword rules for one problem. Next: an LLM judge using the
  STEPS codebook definitions, checked against our ~100 human labels.
* Decision order is fixed by field order. Genie predicates can make it flexible.
* Genie has a `validation` column, but it is commented out in `core/fields.py`, so the
  checker runs in our agent subclass instead.
* The problem text is reconstructed from a STEPS conversation.
