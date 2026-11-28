#!/usr/bin/env bash
# Run the same fig batch with and without ambient-light subtraction and write
# a comparison report to sim/results/evaluation.md.
#
#   sim/evaluate.sh [FIGS] [SEED]      (defaults: 60 figs, seed 2026)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FIGS="${1:-60}"
SEED="${2:-2026}"
RES="${ROOT}/sim/results"

run() {
  local before after
  before=$(ls -d "${RES}"/run-* 2>/dev/null | sort | tail -1 || true)
  "${ROOT}/sim/run.sh" --figs "${FIGS}" --seed "${SEED}" "$@" </dev/null >&2
  after=$(ls -d "${RES}"/run-* | sort | tail -1)
  [[ "${after}" != "${before}" ]] || { echo "no new run directory" >&2; exit 1; }
  echo "${after}"
}

echo "== run 1/2: ambient subtraction ON"
ON=$(run)
echo "== run 2/2: ambient subtraction OFF"
OFF=$(run --no-ambient-subtraction)

python3 "${ROOT}/sim/tools/report.py" "${ON}/summary.json" "${OFF}/summary.json" \
  > "${RES}/evaluation.md"
cat "${RES}/evaluation.md"
