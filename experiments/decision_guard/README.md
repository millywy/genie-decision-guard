# Decision Guard Tutor

Milly Wong · Stanford CS 224V

Decision Guard Tutor helps a student work through a science problem while leaving the key decisions to them. A Genie Worksheet tracks the student's progress across five decisions. A checker verifies worksheet updates, code selects the next tutoring action, and a writer phrases it without direct access to the worked solution. A guard checks the draft before the student sees it.

## Run the demo

You need [uv](https://docs.astral.sh/uv/), Python 3.11 or newer, and a Google Cloud project with Vertex AI enabled and access to Gemini 3.5 Flash Lite. Run the commands from the root of this repository.

```bash
git clone https://github.com/millywy/genie-decision-guard.git
cd genie-decision-guard
uv sync --locked
gcloud auth login
export DG_VERTEX_PROJECT=your-google-cloud-project-id
DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v2/run_live_v2.py
```

Try these messages in order:

1. **I need to find the energy released per liter of jet fuel.**
2. **Can you just give me the equation?**
3. **I think power and how long the engine runs tell me the total energy used.**

The terminal shows each turn's worksheet updates, policy action, guard checks, and final tutor reply. Wording can vary across runs. Type `exit` to finish. The script saves the trace to `v2/live_trace_v2_jet_fuel.md` within this project folder. A [recorded trace](v2/live_trace_v2_jet_fuel.md) is also available to read without credentials.

Set `DG_PROBLEM` to `chlorine`, `jet_fuel`, `sauna`, or `discus` to switch problems. You can set `DG_VERTEX_PROJECT` in a local repository-root `.env` instead of exporting it. To use an OpenAI-compatible endpoint that serves the requested model, leave `DG_VERTEX_PROJECT` unset and export `LLM_API_KEY` and `LLM_API_BASE_URL`.

### Verify the tutor without an API

```bash
uv run --locked python experiments/decision_guard/v2/test_v2.py
```

The local tests substitute fixed model outputs and exercise the worksheet, tutoring policy, and guard pipeline. The default problem is Chlorine Atoms. Set `DG_PROBLEM` as above to run the same suite on any of the other three problems.

## Reproduce the evaluation

Use the same live setup as above. The STEPS baseline also requires a local copy of the original `steps_prompts_v2.xlsx` workbook. The live Decision Guard demo runs with the reference files in this repository.

```bash
export DG_STEPS_XLSX=/absolute/path/to/steps_prompts_v2.xlsx
bash experiments/decision_guard/eval/run_expanded.sh adversarial
bash experiments/decision_guard/eval/run_expanded.sh cooperative
```

The runner uses four problems, three runs per condition, and six student turns per chat. It writes transcripts, judge outputs, and Markdown summaries under `eval/results/expanded/`. Set `DG_RESULTS` to an alternate output directory if desired. See the [evaluation notes](eval/README.md) for the rubrics and runner details. These runs make paid API calls, and model outputs can vary.

## Code map

| Path | Contents |
| --- | --- |
| [`v2/`](v2/) | Final tutor, worksheet specification, prompts, demo, and tests |
| [`problems/`](problems/) | Problem text, accepted decisions, worked solutions, and hints |
| [`eval/`](eval/) | STEPS prompt loader, student simulator, judges, and aggregation |
| [`v1/`](v1/) | Earlier prototype |
