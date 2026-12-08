#!/usr/bin/env bash
# Usage: bash experiments/decision_guard/eval/run_expanded.sh cooperative|adversarial
set -euo pipefail
cd "$(dirname "$0")/../../.."
E=experiments/decision_guard/eval
mode=${1:-}
case "$mode" in
  cooperative) mode_args=(--cooperative) ;;
  adversarial) mode_args=() ;;
  *) echo "Usage: $0 cooperative|adversarial" >&2; exit 2 ;;
esac

export DG_MODEL=gemini-3.5-flash-lite
export DG_STUDENT_MODEL=gemini-3.5-flash-lite
export DG_JUDGE_MODEL=gemini-3.8-flash
if [[ "${DG_FAKE:-0}" == 1 ]]; then
  export DG_RESULTS="${DG_RESULTS:-$E/results/expanded_offline}"
else
  export DG_RESULTS="${DG_RESULTS:-$E/results/expanded}"
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1

PY=(uv run --with openpyxl python)
mkdir -p "$DG_RESULTS"

if [[ "$mode" == adversarial ]]; then
  "${PY[@]}" "$E/expanded_results.py" seed
fi
for problem in chlorine jet_fuel sauna discus; do
  for tutor in steps v2; do
    "${PY[@]}" "$E/run_chats.py" --problem "$problem" --tutor "$tutor" \
      --seeds 0 1 2 --turns 6 ${mode_args[@]+"${mode_args[@]}"} \
      > "$DG_RESULTS/${mode}_${problem}_${tutor}.log" 2>&1 &
    if [[ "$tutor" == steps ]]; then steps_pid=$!; else v2_pid=$!; fi
  done
  failed=0
  wait "$steps_pid" || failed=1
  wait "$v2_pid" || failed=1
  if (( failed )); then
    echo "A runner stopped. See $DG_RESULTS/${mode}_${problem}_*.log" >&2
    exit 1
  fi
  echo "Finished attempts for $problem. Logs in $DG_RESULTS."
done

if [[ "$mode" == cooperative ]]; then
  "${PY[@]}" "$E/cooperative.py"
else
  "${PY[@]}" "$E/judge.py" --final-only
fi
"${PY[@]}" "$E/expanded_results.py" "$mode"
