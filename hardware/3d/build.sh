#!/usr/bin/env bash
# Export every printable part of afla.scad to stl/<part>.stl and a preview
# image of the assembly to img/. Uses a local openscad if there is one,
# otherwise the openscad/openscad Docker image.
#
#   hardware/3d/build.sh            all parts
#   hardware/3d/build.sh rail       one part
set -euo pipefail
cd "$(dirname "$0")"
PARTS=(tray_frame post_head post_column camera_arm arm_gear servo_gear hub_collar arm_cap
       tray_coupler camera_head camera_lamp torch_clamp ir_bracket rail rail_stand
       electronics_tray)
[[ $# -gt 0 ]] && PARTS=("$@")

if command -v openscad >/dev/null; then
  scad() { openscad "$@"; }
else
  scad() { docker run --rm -u "$(id -u):$(id -g)" -v "$PWD":/w -w /w openscad/openscad:latest openscad "$@"; }
fi

mkdir -p stl
for p in "${PARTS[@]}"; do
  echo "== ${p}"
  scad -D "part=\"${p}\"" -o "stl/${p}.stl" afla.scad
done
