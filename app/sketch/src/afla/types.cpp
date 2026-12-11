#include "types.h"

namespace afla {

const char* toString(State s) {
  switch (s) {
    case State::Idle: return "Idle";
    case State::Feeding: return "Feeding";
    case State::Settling: return "Settling";
    case State::Illuminating: return "Illuminating";
    case State::AwaitFrame: return "AwaitFrame";
    case State::AwaitVerdict: return "AwaitVerdict";
    case State::Sorting: return "Sorting";
    case State::Returning: return "Returning";
    case State::Fault: return "Fault";
    case State::ArmMoving: return "ArmMoving";
  }
  return "?";
}

const char* toString(Fault f) {
  switch (f) {
    case Fault::None: return "None";
    case Fault::LidOpen: return "LidOpen";
    case Fault::EStop: return "EStop";
    case Fault::TrayJam: return "TrayJam";
  }
  return "?";
}

const char* toString(Phase p) {
  switch (p) {
    case Phase::Dark: return "Dark";
    case Phase::White: return "White";
    case Phase::Uv: return "Uv";
  }
  return "?";
}

const char* toString(Verdict v) {
  switch (v) {
    case Verdict::None: return "None";
    case Verdict::Clean: return "Clean";
    case Verdict::Suspicious: return "Suspicious";
  }
  return "?";
}

const char* toString(View v) { return v == View::Bottom ? "Bottom" : "Top"; }

}  // namespace afla
