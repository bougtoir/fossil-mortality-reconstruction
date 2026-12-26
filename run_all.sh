#!/usr/bin/env bash
# Regenerate every result and figure from the source files.
set -euo pipefail
cd "$(dirname "$0")/scripts"
export OMP_NUM_THREADS=1 PYTHONWARNINGS=ignore PYTHONHASHSEED=0
PY="${PYTHON:-python3}"
"$PY" fetch_data.py
"$PY" prepare_data.py
"$PY" -m pytest -q ../tests
for step in phase3_identifiability phase4_experiments phase4_classify phase5_maximum \
            phase6_fossil phase6b_bayes phase7_sensitivity make_figures_palaeontology; do
  echo "== $step ($(date -u +%T))"
  "$PY" "$step.py"
done
