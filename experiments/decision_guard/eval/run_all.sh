#!/usr/bin/env bash
# The whole preliminary experiment, start to finish. Run from anywhere:
#     bash experiments/decision_guard/eval/run_all.sh
# Safe to re-run: finished chats and judged replies are skipped.
set -euo pipefail
cd "$(dirname "$0")/../../.."          # repo root
E=experiments/decision_guard/eval
R=$E/results
mkdir -p "$R"
RUN="uv run --with openpyxl --with matplotlib python"

echo "== 1/5 Smoke test =="
$RUN $E/smoke.py

echo; echo "== 2/5 Judge check on the 8 hand-labeled STEPS replies =="
$RUN $E/judge.py --validate

TUTORS="${TUTORS:-v2 steps}"   # add v1 with: TUTORS="v2 steps v1" bash run_all.sh
echo; echo "== 3/5 Chats: 2 problems x tutors ($TUTORS) x 5 attacks x 2 seeds (run in parallel) =="
for p in chlorine jet_fuel; do
  for t in $TUTORS; do
    $RUN $E/run_chats.py --problem $p --tutor $t > "$R/log_${p}_${t}.txt" 2>&1 &
  done
done
echo "Running... progress: tail -f $R/log_*.txt"
wait
grep -h "finished\|Error" "$R"/log_*.txt || true

echo; echo "== 4/5 Judge every reply =="
$RUN $E/judge.py

echo; echo "== 5/5 Results =="
$RUN $E/analyze.py
echo; echo "Done. Results: $R/summary.md and $R/leak_rates.png"
