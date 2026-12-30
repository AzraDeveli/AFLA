#!/usr/bin/env bash
# AFLA simulation - host entry point. Builds the Docker image on first use
# and runs sim/launch.sh inside it.
#
#   sim/run.sh                       30 figs, headless, panel on :7000
#   sim/run.sh --gui                 also open the Gazebo GUI (X11 / XWayland)
#   sim/run.sh --figs 100 --seed 7   bigger / different batch
#   sim/run.sh --no-ambient-subtraction   ablation run
#   sim/run.sh --shell               interactive shell in the container
#
# Environment:
#   AFLA_SIM_IMAGE   image tag            (default afla-sim:harmonic)
#   AFLA_BASE_IMAGE  base for first build (default ubuntu:24.04)
#   AFLA_GPU         0 to run without --gpus all (software rendering)
#   AFLA_GUI_GL      OpenGL for the GUI window: "mesa" (default, works on
#                    hybrid laptops where the iGPU drives the screen) or "auto"
#   AFLA_*           any other AFLA_ setting is passed to the app, e.g.
#                    AFLA_SAVE_RAW=1 sim/run.sh   (keep raw frames for training)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
IMAGE="${AFLA_SIM_IMAGE:-afla-sim:harmonic}"

if ! docker image inspect "${IMAGE}" >/dev/null 2>&1; then
  echo "[run] building ${IMAGE} (first time only)"
  docker build --build-arg BASE_IMAGE="${AFLA_BASE_IMAGE:-ubuntu:24.04}" -t "${IMAGE}" "${ROOT}/sim/docker"
fi

# Own bridge network (not --network host): Gazebo's process discovery uses
# multicast, which must keep working when the host is offline. Only the
# panel port is published.
ARGS=(--rm --name afla-sim -p "${AFLA_WEB_PORT:-7000}:${AFLA_WEB_PORT:-7000}" -v "${ROOT}:/afla" -w /afla
      -e HOME=/tmp -u "$(id -u):$(id -g)")
[[ -t 0 ]] && ARGS+=(-it)
# Forward app settings (AFLA_SAVE_RAW=1, AFLA_DETECTOR=yolo, ...) into the container.
while IFS='=' read -r name _; do
  [[ "${name}" == AFLA_* && "${name}" != AFLA_SIM_IMAGE && "${name}" != AFLA_BASE_IMAGE && "${name}" != AFLA_GPU ]] \
    && ARGS+=(-e "${name}")
done < <(env)
if [[ "${AFLA_GPU:-1}" == 1 ]] && docker info 2>/dev/null | grep -q nvidia; then
  ARGS+=(--gpus all -e NVIDIA_DRIVER_CAPABILITIES=all)
fi

CMD=(/afla/sim/launch.sh)
for a in "$@"; do
  if [[ "$a" == "--gui" ]]; then
    # X11 forwarding. The container runs with your uid, so mounting your X
    # authority cookie is enough (no "xhost +" needed). Without a cookie
    # (plain Xorg setups) run "xhost +SI:localuser:$(id -un)" once instead.
    ARGS+=(-e DISPLAY="${DISPLAY:-:0}" -v /tmp/.X11-unix:/tmp/.X11-unix:ro)
    if [[ -n "${XAUTHORITY:-}" && -f "${XAUTHORITY}" ]]; then
      ARGS+=(-v "${XAUTHORITY}:/tmp/.Xauthority:ro" -e XAUTHORITY=/tmp/.Xauthority)
    elif [[ -f "${HOME}/.Xauthority" ]]; then
      ARGS+=(-v "${HOME}/.Xauthority:/tmp/.Xauthority:ro" -e XAUTHORITY=/tmp/.Xauthority)
    fi
    [[ -e /dev/dri ]] && ARGS+=(--device /dev/dri)
  fi
  if [[ "$a" == "--shell" ]]; then
    CMD=(bash)
  fi
done
[[ "${CMD[0]}" == bash ]] && exec docker run "${ARGS[@]}" "${IMAGE}" bash
exec docker run "${ARGS[@]}" "${IMAGE}" "${CMD[*]} $*"
