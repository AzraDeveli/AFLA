#!/usr/bin/env bash
# AFLA full simulation launcher (runs INSIDE the afla-sim container).
#
#   Gazebo world  +  MCU simulator (firmware core)  +  world manager
#   (figs, fluorescence, judge)  +  AFLA Linux app (camera, model, panel)
#
# Usage: sim/launch.sh [--gui] [--figs N] [--infected F] [--hidden F] [--seed S]
#                      [--no-ambient-subtraction] [--detector NAME]
#                      [--no-autostart] [--keep-running]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${ROOT}/build"
LOGS="${ROOT}/sim/results/logs"
mkdir -p "${BUILD}" "${LOGS}"

GUI=0 FIGS=30 INFECTED=0.3 HIDDEN=0.1 SEED=42 AMBIENT=true DETECTOR=auto AUTOSTART=1 KEEP=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --gui) GUI=1 ;;
    --figs) FIGS="$2"; shift ;;
    --infected) INFECTED="$2"; shift ;;
    --hidden) HIDDEN="$2"; shift ;;
    --seed) SEED="$2"; shift ;;
    --no-ambient-subtraction) AMBIENT=false ;;
    --detector) DETECTOR="$2"; shift ;;
    --no-autostart) AUTOSTART=0 ;;
    --keep-running) KEEP=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
  shift
done

PIDS=()
cleanup() {
  trap - EXIT INT TERM
  echo "[launch] stopping..."
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
  pkill -f "gz sim -s" 2>/dev/null || true
  pkill -f "gz sim -g" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[launch] building MCU simulator (firmware core from app/sketch/src)"
cmake -S "${ROOT}/sim/mcu_sim" -B "${BUILD}/mcu_sim" -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build "${BUILD}/mcu_sim" -j"$(nproc)" >/dev/null

echo "[launch] starting Gazebo server (headless rendering)"
gz sim -s -r --headless-rendering "${ROOT}/sim/worlds/afla_cabin.sdf" >"${LOGS}/gazebo.log" 2>&1 &
PIDS+=($!)
for _ in $(seq 120); do
  gz topic -l 2>/dev/null | grep -q "^/afla/camera$" && break
  sleep 0.5
done
gz topic -l | grep -q "^/afla/camera$" || { echo "[launch] Gazebo did not come up, see ${LOGS}/gazebo.log"; exit 1; }

if [[ "${GUI}" == 1 ]]; then
  echo "[launch] starting Gazebo GUI"
  # The GUI window is drawn by the GPU that drives the screen. On hybrid
  # laptops that is the integrated GPU, so use Mesa for the GUI only; the
  # server keeps rendering the cameras on the NVIDIA GPU (EGL, headless).
  if [[ "${AFLA_GUI_GL:-mesa}" == mesa && -f /usr/share/glvnd/egl_vendor.d/50_mesa.json ]]; then
    __GLX_VENDOR_LIBRARY_NAME=mesa \
    __EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json \
      gz sim -g >"${LOGS}/gazebo_gui.log" 2>&1 &
  else
    gz sim -g >"${LOGS}/gazebo_gui.log" 2>&1 &
  fi
  PIDS+=($!)
fi

echo "[launch] starting MCU simulator"
"${BUILD}/mcu_sim/afla_mcu_sim" --world afla --port 5555 >"${LOGS}/mcu.log" 2>&1 &
PIDS+=($!)

RUN_ID="run-$(date +%Y%m%d-%H%M%S)"
RUN_DIR="${ROOT}/sim/results/${RUN_ID}"
mkdir -p "${RUN_DIR}/media"

LABEL="ambient_subtraction=${AMBIENT} detector=${DETECTOR}"
echo "[launch] generating and feeding ${FIGS} figs (infected ${INFECTED}, seed ${SEED})"
: >"${LOGS}/world.log"
python3 "${ROOT}/sim/tools/world_manager.py" --figs "${FIGS}" --infected "${INFECTED}" --hidden "${HIDDEN}" \
  --seed "${SEED}" --label "${LABEL}" --out "${RUN_DIR}" > >(tee "${LOGS}/world.log") 2>&1 &
WORLD_PID=$!
PIDS+=("${WORLD_PID}")
# The app starts the belt at once and stops it again when no fig arrives, so
# wait until the fig meshes are ready.
until grep -q "feeding" "${LOGS}/world.log"; do
  kill -0 "${WORLD_PID}" 2>/dev/null || { echo "[launch] world manager failed, see ${LOGS}/world.log"; exit 1; }
  sleep 0.2
done

echo "[launch] starting AFLA app (panel: http://localhost:7000)"
AFLA_PLATFORM=sim AFLA_AUTOSTART="${AUTOSTART}" AFLA_DETECTOR="${AFLA_DETECTOR:-${DETECTOR}}" \
AFLA_AMBIENT_SUBTRACTION="${AMBIENT}" \
AFLA_DATA_DIR="${ROOT}/sim/results/app_data" \
AFLA_MEDIA_DIR="${RUN_DIR}/media" AFLA_BATCH_NAME="${RUN_ID}" \
  python3 "${ROOT}/app/python/main.py" >"${LOGS}/app.log" 2>&1 &
PIDS+=($!)

wait "${WORLD_PID}"
cp "${LOGS}"/*.log "${RUN_DIR}/" 2>/dev/null || true

if [[ "${KEEP}" == 1 ]]; then
  echo "[launch] run finished, keeping everything up (Ctrl+C to stop)"
  wait
fi
