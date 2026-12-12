#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

DRY_RUN=0
PUSH=1
MESSAGE=""

usage() {
  cat <<'EOF'
Usage: sim/publish-samples.sh [--dry-run] [--no-push] [-m MESSAGE]

Selects the first, middle, and last full-size images from the latest
completed simulation run, including matching underside images when present.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --no-push) PUSH=0 ;;
    -m|--message)
      [[ $# -ge 2 ]] || { echo "missing commit message" >&2; exit 2; }
      MESSAGE="$2"
      shift
      ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

git rev-parse --is-inside-work-tree >/dev/null

RUN_ID=""
while IFS= read -r candidate; do
  if [[ -f "sim/results/${candidate}/summary.json" && -d "sim/results/${candidate}/media" ]]; then
    RUN_ID="${candidate}"
    break
  fi
done < <(find sim/results -mindepth 1 -maxdepth 1 -type d -name 'run-*' -printf '%f\n' | sort -r)

if [[ -z "${RUN_ID}" ]]; then
  echo "no completed simulation run found under sim/results" >&2
  exit 1
fi

MEDIA_DIR="sim/results/${RUN_ID}/media"
mapfile -t frames < <(
  find "${MEDIA_DIR}" -maxdepth 1 -type f -regextype posix-extended \
    -regex '.*/fig_[0-9]+_[0-9]{6}\.jpg' -printf '%f\n' | sort
)

if [[ ${#frames[@]} -eq 0 ]]; then
  echo "no full-size fig images found in ${MEDIA_DIR}" >&2
  exit 1
fi

count=${#frames[@]}
indices=(0 "$(((count - 1) / 2))" "$((count - 1))")
declare -A chosen_frames=()
selected=()
for index in "${indices[@]}"; do
  frame="${frames[index]}"
  [[ -z "${chosen_frames[${frame}]+x}" ]] || continue
  chosen_frames["${frame}"]=1
  selected+=("${MEDIA_DIR}/${frame}")

  underside="${MEDIA_DIR}/${frame%.jpg}_bottom.jpg"
  [[ ! -f "${underside}" ]] || selected+=("${underside}")
done

if [[ -z "${MESSAGE}" ]]; then
  MESSAGE="Add sample images from ${RUN_ID}"
fi

echo "Run: ${RUN_ID}"
echo "Selected images:"
printf '  %s\n' "${selected[@]}"

if [[ "${DRY_RUN}" == 1 ]]; then
  echo "Dry run; nothing staged, committed, or pushed."
  exit 0
fi

git add -f -- "${selected[@]}"
if git diff --cached --quiet HEAD -- "${selected[@]}"; then
  echo "Selected images have no changes to commit."
  exit 0
fi

git commit --only -m "${MESSAGE}" -- "${selected[@]}"
if [[ "${PUSH}" == 1 ]]; then
  git push
fi
