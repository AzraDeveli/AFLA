#!/usr/bin/env bash
# Compile, upload and monitor one bench sketch on the UNO Q over ADB.
# Usage: tests/bench/run.sh 01_switches [--build-only]
set -euo pipefail
cd "$(dirname "$0")"

name="${1:-}"; name="${name%/}"
if [[ -z "$name" || ! -f "$name/$name.ino" ]]; then
  echo "Kullanim: $0 <test> [--build-only]"; echo "Testler:"; ls -d [0-9]*/ | tr -d /
  exit 1
fi
remote="/home/arduino/bench/$name"

adb get-state >/dev/null

# The board ships every library we need except Servo.
if [[ "$name" == 05_servo ]] && ! adb shell 'test -d ~/Arduino/libraries/Servo'; then
  tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
  curl -fsSo "$tmp/servo.zip" https://downloads.arduino.cc/libraries/github.com/arduino-libraries/Servo-1.3.0.zip
  echo "d25b0d77f10a810d24876c570410f32cc3129f9cc3d0370c861a278b969b4b38  $tmp/servo.zip" | sha256sum -c --quiet
  unzip -q "$tmp/servo.zip" -d "$tmp"
  adb shell 'mkdir -p ~/Arduino/libraries'
  adb push "$tmp/Servo-1.3.0" /home/arduino/Arduino/libraries/Servo >/dev/null
fi

adb shell "mkdir -p $remote"
adb push "$name/$name.ino" ../../app/sketch/pins.h "$remote/" >/dev/null

upload=--upload; [[ "${2:-}" == --build-only ]] && upload=
adb shell "libs=; for d in ~/.arduino15/internal/{Arduino_RouterBridge,Arduino_RPClite,MsgPack,DebugLog,Arx}*/*/; do libs=\"\$libs --library \$d\"; done
  arduino-cli compile -b arduino:zephyr:unoq $upload \$libs $remote"

[[ -z "$upload" ]] && exit 0
echo "--- Seri ekran (cikis: Ctrl+C) ---"
adb shell -t arduino-app-cli monitor
