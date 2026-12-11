// AFLA firmware core - sort cycle state machine.
//
//   Idle --Start--> Feeding --fig on tray--> Settling (belt overrun, then
//   belt stop and settle) --> [Illuminating ->
//   AwaitFrame] x {Dark, White, Uv} --> AwaitVerdict
//     --Suspicious--> Sorting
//     --Clean (top view)--> ArmMoving (arm swings under the mica tray)
//         --> [Illuminating -> AwaitFrame] x {Dark, White, Uv}
//         --> AwaitVerdict --> ArmMoving (arm back up) --> Sorting
//   Sorting --> Returning --> Feeding (or Idle after Stop)
//
//   The tray only tilts with the arm up, so a falling fig never meets it.
//
//   Any state --lid open / e-stop--> Fault (latched, outputs off)
//   Fault --Reset (cabin safe)--> Idle (fig left on tray is rejected first)
//
// Design rules:
//   * Non-blocking: tick() never waits, so safety is checked every loop.
//   * Fail-safe: every wait on the Linux side has a timeout; when in doubt
//     the fig goes to the suspicious bin.
//   * UV is never on longer than Config::uv_max_pulse_ms, whatever happens.
//   * All public methods must be called from the same thread (the sketch
//     uses Bridge.provide_safe so RPC handlers run in loop()). The only
//     exception is emergencyStop(), which is ISR-safe.
#pragma once

#include <stdint.h>

#include "config.h"
#include "hal.h"
#include "types.h"

namespace afla {

struct Counters {
  uint32_t clean = 0;
  uint32_t suspicious = 0;
  uint32_t forced = 0;  // suspicious because of a timeout / fault
};

class Controller {
 public:
  Controller(Hal& hal, HostLink& link, const Config& cfg = Config());

  // Put every actuator into its safe position. Call once from setup().
  void begin();
  // Advance the state machine. Call as often as possible from loop().
  void tick();

  // --- inputs from the Linux side ----------------------------------------
  void command(Command cmd);
  void onFrameCaptured(uint32_t seq, Phase phase);
  void onVerdict(uint32_t seq, Verdict verdict);
  void onHeartbeat();

  // ISR-safe: cuts UV, white LEDs and the belt immediately. The fault is
  // latched on the next tick(). Hook it to the lid / e-stop interrupts.
  void emergencyStop();

  // --- introspection -----------------------------------------------------
  State state() const { return state_; }
  Fault fault() const { return fault_; }
  Phase phase() const { return phase_; }
  View view() const { return view_; }
  uint32_t seq() const { return seq_; }
  bool running() const { return run_; }
  bool uvOn() const { return uv_on_; }
  const Counters& counters() const { return counters_; }
  const Config& config() const { return cfg_; }

 private:
  void enter(State s);
  bool elapsed(uint32_t since, uint32_t ms) const;
  bool checkSafety();
  void raiseFault(Fault f);
  void allOff();
  void setUv(bool on);
  void beginPhase(Phase p);
  void lightsFor(Phase p);
  void onPhaseTimeout();
  void nextFig();
  bool hostLost();
  void startSort(Verdict v, uint8_t flags);
  void tilt();
  void moveArm(View v);

  Hal& hal_;
  HostLink& link_;
  Config cfg_;

  State state_ = State::Idle;
  Fault fault_ = Fault::None;
  Phase phase_ = Phase::Dark;
  View view_ = View::Top;
  uint32_t now_ = 0;
  uint32_t state_since_ = 0;
  uint32_t seq_ = 0;
  bool run_ = false;
  bool belt_overrun_ = false;  // belt still pushing the fig onto the tray

  // capture
  uint8_t phase_retries_ = 0;
  bool frame_acked_ = false;

  // UV bookkeeping
  bool uv_on_ = false;
  uint32_t uv_on_since_ = 0;
  uint32_t uv_off_since_ = 0;

  // decision / sort
  Verdict verdict_ = Verdict::None;
  bool verdict_received_ = false;
  uint8_t sort_flags_ = 0;
  uint8_t sort_attempts_ = 0;

  uint32_t last_heartbeat_ = 0;
  bool host_lost_reported_ = false;

  volatile bool estop_request_ = false;
  Counters counters_;
};

}  // namespace afla
