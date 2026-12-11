// AFLA firmware core - shared enums and value types.
//
// This header is portable C++ (no Arduino dependency). It is compiled both
// into the UNO Q sketch (STM32U585) and into the native Gazebo MCU simulator.
#pragma once

#include <stdint.h>

namespace afla {

// Illumination phase of one capture. Values are part of the Bridge protocol
// (see docs/protocol.md) - do not renumber.
enum class Phase : uint8_t {
  Dark = 0,   // all LEDs off: ambient / stray light reference frame
  White = 1,  // white LEDs on: shape, colour, texture
  Uv = 2,     // 365 nm UV-A pulse: fluorescence (+ ambient)
};
constexpr uint8_t kPhaseCount = 3;

// Which side of the fig the camera arm looks at. The tray floor is clear
// mica, so the arm can swing under it. Values are part of the protocol.
enum class View : uint8_t {
  Top = 0,     // arm up, looking down at the fig
  Bottom = 1,  // arm swung under the tray, looking up through the mica
};

// Sorting decision. Values are part of the Bridge protocol.
enum class Verdict : uint8_t {
  None = 0,
  Clean = 1,
  Suspicious = 2,
};

// Main controller states. Values are reported to the Linux side.
enum class State : uint8_t {
  Idle = 0,          // belt stopped, waiting for Start
  Feeding = 1,       // belt running until a fig lands on the tray
  Settling = 2,      // belt stopped, fig comes to rest on the tray
  Illuminating = 3,  // LEDs set for the current phase, waiting for exposure
  AwaitFrame = 4,    // frame requested from Linux, waiting for ack
  AwaitVerdict = 5,  // all frames captured, waiting for the model result
  Sorting = 6,       // tray tilted towards the clean / suspicious bin
  Returning = 7,     // tray going back to level
  Fault = 8,         // latched safety stop, needs Reset
  ArmMoving = 9,     // camera arm swinging between the top and bottom view
};

// Why the controller is in State::Fault (or why a fig was force-rejected).
enum class Fault : uint8_t {
  None = 0,
  LidOpen = 1,
  EStop = 2,
  TrayJam = 3,  // fig still on the tray after tilting twice
};

// Commands accepted from the Linux side.
enum class Command : uint8_t {
  Start = 1,  // start continuous sorting
  Stop = 2,   // finish the current fig, then go Idle
  Reset = 3,  // clear a latched fault (only if the cabin is safe)
};

// Asynchronous events reported to the Linux side (afla_event).
enum class Event : uint8_t {
  StateChanged = 1,     // arg = new State
  FaultRaised = 2,      // arg = Fault
  FaultCleared = 3,     // arg = 0
  FeedEmpty = 4,        // no fig arrived within feed_timeout_ms; arg = 0
  FrameTimeout = 5,     // Linux did not ack a frame; arg = Phase
  VerdictTimeout = 6,   // Linux did not decide in time; arg = seq
  UvPulseCapped = 7,    // UV hard-limit cut the pulse; arg = on-time ms
  HostLost = 8,         // no heartbeat from Linux; arg = ms since last
  StaleMessage = 9,     // ack / verdict for a different seq; arg = seq
};

// Flags in afla_sorted.
enum SortFlags : uint8_t {
  kSortForced = 1u << 0,  // verdict was not the model's (timeout / fault)
};

const char* toString(State s);
const char* toString(Fault f);
const char* toString(Phase p);
const char* toString(Verdict v);
const char* toString(View v);

}  // namespace afla
