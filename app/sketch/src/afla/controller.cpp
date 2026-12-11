#include "controller.h"

namespace afla {

Controller::Controller(Hal& hal, HostLink& link, const Config& cfg)
    : hal_(hal), link_(link), cfg_(cfg) {}

void Controller::begin() {
  now_ = hal_.nowMs();
  allOff();
  hal_.setTrayAngle(cfg_.tray_level_deg);
  hal_.setArmAngle(cfg_.arm_top_deg);
  view_ = View::Top;
  uv_off_since_ = now_ - cfg_.uv_min_off_ms;  // first pulse allowed at once
  last_heartbeat_ = now_;
  state_ = State::Idle;
  state_since_ = now_;
  hal_.showStatus(state_, fault_);
  // A cabin that is unsafe at power-up latches a fault right away.
  checkSafety();
}

// ---------------------------------------------------------------------------
// helpers

bool Controller::elapsed(uint32_t since, uint32_t ms) const {
  return static_cast<uint32_t>(now_ - since) >= ms;  // wrap-around safe
}

void Controller::enter(State s) {
  state_ = s;
  state_since_ = now_;
  hal_.showStatus(state_, fault_);
  link_.reportEvent(Event::StateChanged, static_cast<uint32_t>(s));
}

void Controller::setUv(bool on) {
  if (on == uv_on_) return;
  uv_on_ = on;
  if (on) {
    uv_on_since_ = now_;
    hal_.setUv(cfg_.uv_duty);
  } else {
    uv_off_since_ = now_;
    hal_.setUv(0);
  }
}

void Controller::allOff() {
  belt_overrun_ = false;
  setUv(false);
  hal_.setUv(0);  // unconditional: also covers emergencyStop() from an ISR
  hal_.setWhite(0);
  hal_.setBelt(false);
}

void Controller::emergencyStop() {
  // Called from interrupt context: touch outputs and a flag only.
  hal_.setUv(0);
  hal_.setWhite(0);
  hal_.setBelt(false);
  estop_request_ = true;
}

void Controller::raiseFault(Fault f) {
  allOff();
  hal_.setTrayAngle(cfg_.tray_level_deg);
  run_ = false;
  if (state_ == State::Fault && fault_ == f) return;
  fault_ = f;
  link_.reportEvent(Event::FaultRaised, static_cast<uint32_t>(f));
  enter(State::Fault);
}

// Returns true when the cabin is unsafe (and the fault has been latched).
bool Controller::checkSafety() {
  const bool isr = estop_request_;
  estop_request_ = false;
  if (hal_.estopActive()) {
    raiseFault(Fault::EStop);
    return true;
  }
  if (!hal_.lidClosed()) {
    raiseFault(Fault::LidOpen);
    return true;
  }
  if (isr && state_ != State::Fault) {
    // Interrupt fired but the input is already back to normal (bounce or a
    // very short open). Outputs were cut, so treat it as a lid fault.
    raiseFault(Fault::LidOpen);
    return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// inputs

void Controller::command(Command cmd) {
  now_ = hal_.nowMs();
  switch (cmd) {
    case Command::Start:
      if (state_ == State::Fault) return;  // must Reset first
      run_ = true;
      last_heartbeat_ = now_;
      host_lost_reported_ = false;
      if (state_ == State::Idle) nextFig();
      break;
    case Command::Stop:
      run_ = false;
      if (state_ == State::Feeding) {
        hal_.setBelt(false);
        enter(State::Idle);
      }
      break;
    case Command::Reset:
      if (state_ != State::Fault) return;
      if (hal_.estopActive() || !hal_.lidClosed()) return;  // still unsafe
      fault_ = Fault::None;
      link_.reportEvent(Event::FaultCleared, 0);
      if (hal_.figOnTray()) {
        // The fig on the tray was never fully inspected: reject it.
        ++seq_;
        startSort(Verdict::Suspicious, kSortForced);
      } else {
        // IR sits on the arm: bring it back up before the next fig.
        if (view_ != View::Top) {
          view_ = View::Top;
          hal_.setArmAngle(cfg_.arm_top_deg);
        }
        enter(State::Idle);
      }
      break;
  }
}

void Controller::onFrameCaptured(uint32_t seq, Phase phase) {
  if (state_ != State::AwaitFrame || seq != seq_ || phase != phase_) {
    link_.reportEvent(Event::StaleMessage, seq);
    return;
  }
  frame_acked_ = true;
}

void Controller::onVerdict(uint32_t seq, Verdict verdict) {
  if (seq != seq_ || verdict == Verdict::None ||
      (state_ != State::AwaitVerdict && state_ != State::AwaitFrame &&
       state_ != State::Illuminating)) {
    link_.reportEvent(Event::StaleMessage, seq);
    return;
  }
  verdict_ = verdict;
  verdict_received_ = true;
}

void Controller::onHeartbeat() { last_heartbeat_ = hal_.nowMs(); host_lost_reported_ = false; }

// ---------------------------------------------------------------------------
// cycle

bool Controller::hostLost() {
  if (!elapsed(last_heartbeat_, cfg_.host_timeout_ms)) return false;
  // Linux is not alive: do not feed figs nobody can inspect.
  run_ = false;
  hal_.setBelt(false);
  if (!host_lost_reported_) {
    link_.reportEvent(Event::HostLost, now_ - last_heartbeat_);
    host_lost_reported_ = true;
  }
  enter(State::Idle);
  return true;
}

void Controller::nextFig() {
  if (!run_) {
    enter(State::Idle);
    return;
  }
  if (hostLost()) return;
  hal_.setBelt(true);
  enter(State::Feeding);
}

void Controller::lightsFor(Phase p) {
  hal_.setWhite(p == Phase::White ? cfg_.white_duty : 0);
  setUv(p == Phase::Uv);
}

void Controller::beginPhase(Phase p) {
  phase_ = p;
  frame_acked_ = false;
  if (p == Phase::Uv && !elapsed(uv_off_since_, cfg_.uv_min_off_ms)) {
    // Thermal cooldown not over yet: keep LEDs dark and wait in
    // Illuminating; tick() retries when the cooldown has passed.
    hal_.setWhite(0);
    setUv(false);
    enter(State::Illuminating);
    return;
  }
  lightsFor(p);
  enter(State::Illuminating);
}

void Controller::onPhaseTimeout() {
  link_.reportEvent(Event::FrameTimeout, static_cast<uint32_t>(phase_));
  setUv(false);
  hal_.setWhite(0);
  if (phase_retries_ < cfg_.capture_retries) {
    ++phase_retries_;
    beginPhase(phase_);
    return;
  }
  // Could not capture a complete set: fail safe.
  startSort(Verdict::Suspicious, kSortForced);
}

void Controller::startSort(Verdict v, uint8_t flags) {
  setUv(false);
  hal_.setWhite(0);
  hal_.setBelt(false);
  verdict_ = v;
  sort_flags_ = flags;
  sort_attempts_ = 0;
  if (view_ != View::Top) {
    moveArm(View::Top);  // ArmMoving tilts the tray once the arm is up
    return;
  }
  tilt();
}

void Controller::tilt() {
  hal_.setTrayAngle(verdict_ == Verdict::Clean ? cfg_.tray_clean_deg
                                               : cfg_.tray_suspect_deg);
  enter(State::Sorting);
}

void Controller::moveArm(View v) {
  view_ = v;
  hal_.setArmAngle(v == View::Top ? cfg_.arm_top_deg : cfg_.arm_bottom_deg);
  enter(State::ArmMoving);
}

void Controller::tick() {
  now_ = hal_.nowMs();

  // 1) Safety first, every tick.
  if (state_ != State::Fault) {
    if (checkSafety()) return;
  } else {
    estop_request_ = false;
    allOff();  // keep everything off while latched
    return;
  }

  // 2) UV hard limit, independent of the state machine.
  if (uv_on_ && elapsed(uv_on_since_, cfg_.uv_max_pulse_ms)) {
    const uint32_t on_ms = now_ - uv_on_since_;
    setUv(false);
    link_.reportEvent(Event::UvPulseCapped, on_ms);
  }

  // 3) State machine.
  switch (state_) {
    case State::Idle:
    case State::Fault:
      break;

    case State::Feeding:
      if (hostLost()) break;
      if (hal_.figOnTray()) {
        belt_overrun_ = true;  // belt stops after feed_overrun_ms
        ++seq_;
        view_ = View::Top;
        verdict_received_ = false;
        verdict_ = Verdict::None;
        enter(State::Settling);
      } else if (elapsed(state_since_, cfg_.feed_timeout_ms)) {
        hal_.setBelt(false);
        run_ = false;
        link_.reportEvent(Event::FeedEmpty, 0);
        enter(State::Idle);
      }
      break;

    case State::Settling:
      if (belt_overrun_) {
        if (elapsed(state_since_, cfg_.feed_overrun_ms)) {
          hal_.setBelt(false);
          belt_overrun_ = false;
          state_since_ = now_;  // settle time starts when the belt stops
        }
      } else if (elapsed(state_since_, cfg_.settle_ms)) {
        phase_retries_ = 0;
        beginPhase(Phase::Dark);
      }
      break;

    case State::Illuminating:
      if (phase_ == Phase::Uv && !uv_on_) {
        // Either waiting for the thermal cooldown or the pulse was capped.
        if (elapsed(uv_off_since_, cfg_.uv_min_off_ms)) {
          lightsFor(Phase::Uv);
          state_since_ = now_;  // restart exposure settle
        }
        break;
      }
      if (elapsed(state_since_, cfg_.light_settle_ms)) {
        link_.requestFrame(seq_, phase_, view_);
        enter(State::AwaitFrame);
      }
      break;

    case State::AwaitFrame:
      if (frame_acked_) {
        phase_retries_ = 0;
        if (phase_ == Phase::Dark) {
          beginPhase(Phase::White);
        } else if (phase_ == Phase::White) {
          beginPhase(Phase::Uv);
        } else {
          // UV frame is in: switch UV off immediately (short pulse).
          setUv(false);
          hal_.setWhite(0);
          enter(State::AwaitVerdict);
        }
      } else if (phase_ == Phase::Uv && !uv_on_) {
        // UV was capped before the frame arrived: the frame (if any) may be
        // under-exposed, so treat it as a timeout and retry.
        onPhaseTimeout();
      } else if (elapsed(state_since_, cfg_.frame_timeout_ms)) {
        onPhaseTimeout();
      }
      break;

    case State::AwaitVerdict:
      if (verdict_received_ && verdict_ == Verdict::Clean && view_ == View::Top) {
        // Clean from above: the spots may be underneath. Look from below.
        verdict_received_ = false;
        verdict_ = Verdict::None;
        moveArm(View::Bottom);
      } else if (verdict_received_) {
        startSort(verdict_, 0);
      } else if (elapsed(state_since_, cfg_.verdict_timeout_ms)) {
        link_.reportEvent(Event::VerdictTimeout, seq_);
        startSort(Verdict::Suspicious, kSortForced);
      }
      break;

    case State::ArmMoving:
      if (!elapsed(state_since_, cfg_.arm_move_ms)) break;
      if (view_ == View::Bottom) {
        phase_retries_ = 0;
        beginPhase(Phase::Dark);
      } else {
        tilt();  // arm is up again: sort the verdict stored by startSort()
      }
      break;

    case State::Sorting:
      if (elapsed(state_since_, cfg_.sort_hold_ms)) {
        hal_.setTrayAngle(cfg_.tray_level_deg);
        enter(State::Returning);
      }
      break;

    case State::Returning:
      if (elapsed(state_since_, cfg_.return_ms)) {
        if (hal_.figOnTray()) {
          if (sort_attempts_ < cfg_.sort_retries) {
            ++sort_attempts_;
            hal_.setTrayAngle(verdict_ == Verdict::Clean
                                  ? cfg_.tray_clean_deg
                                  : cfg_.tray_suspect_deg);
            enter(State::Sorting);
          } else {
            raiseFault(Fault::TrayJam);
          }
          break;
        }
        if (verdict_ == Verdict::Clean) {
          ++counters_.clean;
        } else {
          ++counters_.suspicious;
          if (sort_flags_ & kSortForced) ++counters_.forced;
        }
        link_.reportSorted(seq_, verdict_, sort_flags_);
        nextFig();
      }
      break;
  }
}

}  // namespace afla
