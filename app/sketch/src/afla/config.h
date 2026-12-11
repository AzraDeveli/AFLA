// AFLA firmware core - tunable timing and mechanical parameters.
//
// Every timing in the sort cycle lives here so that the hardware build and the
// simulator use the same numbers. Defaults target ~1.5 s per fig.
#pragma once

#include <stdint.h>

namespace afla {

struct Config {
  // --- feeding ----------------------------------------------------------
  // Give up (go Idle, report FeedEmpty) if no fig reaches the tray.
  uint32_t feed_timeout_ms = 10000;
  // Belt keeps running this long after the IR sensor sees the fig, so a fig
  // that is still leaning on the belt end is pushed completely onto the tray.
  // The belt pushes it to the tray centre (under 20 mm of travel at 60 mm/s).
  uint32_t feed_overrun_ms = 500;
  // Belt stopped -> fig stops rolling on the tray.
  uint32_t settle_ms = 250;

  // --- illumination / capture ------------------------------------------
  // LED switched -> camera exposure reflects the new light. A free-running
  // 30 fps USB camera needs >= 2 frame periods (66 ms) to deliver a frame
  // that was exposed entirely under the new light.
  uint32_t light_settle_ms = 80;
  // Maximum time Linux may take to grab a frame after afla_capture.
  uint32_t frame_timeout_ms = 400;
  // How many times one phase is re-tried after a frame timeout before the
  // fig is force-rejected.
  uint8_t capture_retries = 1;

  // --- UV-A safety / thermal --------------------------------------------
  // Hard cap for one UV pulse. Enforced on every tick regardless of state:
  // high-power 365 nm LEDs drift in wavelength when they heat up, and UV
  // must never stay on if the Linux side stalls.
  uint32_t uv_max_pulse_ms = 300;
  // Minimum dark time between two UV pulses (thermal duty-cycle limit).
  uint32_t uv_min_off_ms = 250;

  // --- decision ---------------------------------------------------------
  // Linux must answer within this time after the last frame, otherwise the
  // fig goes to the suspicious bin (fail-safe).
  uint32_t verdict_timeout_ms = 1200;
  // Stop feeding new figs if Linux sends no heartbeat for this long.
  uint32_t host_timeout_ms = 3000;

  // --- tray (servo) -----------------------------------------------------
  // 55 deg tilt: at 45 deg sticky figs stayed behind the 2 mm side lips.
  int16_t tray_level_deg = 90;
  int16_t tray_clean_deg = 35;      // tilt towards the clean bin
  int16_t tray_suspect_deg = 145;   // tilt towards the suspicious bin
  uint32_t sort_hold_ms = 500;      // time the tray stays tilted
  uint32_t return_ms = 350;         // time for the tray to level again
  uint8_t sort_retries = 1;         // extra tilts if the fig did not drop

  // --- camera arm (second servo, coaxial with the tray hinge) -----------
  // The arm carries camera, LEDs and IR sensor. A fig that looks clean from
  // the top is inspected again from below through the mica floor.
  int16_t arm_top_deg = 0;
  int16_t arm_bottom_deg = 180;
  uint32_t arm_move_ms = 700;       // 180 deg swing incl. settling (MG996R loaded)

  // --- LED drive (0-255 PWM duty) ----------------------------------------
  uint8_t white_duty = 255;
  uint8_t uv_duty = 255;
};

}  // namespace afla
