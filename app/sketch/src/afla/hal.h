// AFLA firmware core - hardware and host abstraction.
//
// The controller only talks to the outside world through these two
// interfaces:
//   * Hal      - pins, timers and actuators on the MCU (or their simulation)
//   * HostLink - messages to the Linux side (Bridge RPC or its simulation)
//
// Implementations:
//   app/sketch/unoq_hal.*          -> real UNO Q pins + Arduino_RouterBridge
//   sim/mcu_sim/gz_hal.*            -> Gazebo topics + TCP bridge
//   tests/firmware/fakes.h          -> deterministic unit-test doubles
#pragma once

#include <stdint.h>

#include "types.h"

namespace afla {

class Hal {
 public:
  virtual ~Hal() = default;

  // Monotonic milliseconds (wrap-around safe arithmetic is used).
  virtual uint32_t nowMs() = 0;

  // Actuators ---------------------------------------------------------------
  virtual void setBelt(bool run) = 0;
  virtual void setWhite(uint8_t duty) = 0;
  virtual void setUv(uint8_t duty) = 0;
  virtual void setTrayAngle(int16_t deg) = 0;
  virtual void setArmAngle(int16_t deg) = 0;  // camera arm servo

  // Sensors -----------------------------------------------------------------
  virtual bool figOnTray() = 0;    // IR sensor looking at the tray
  virtual bool lidClosed() = 0;    // cabin door limit switch
  virtual bool estopActive() = 0;  // emergency stop (latched mushroom)

  // Optional status display (8x13 LED matrix on the UNO Q).
  virtual void showStatus(State /*state*/, Fault /*fault*/) {}
};

class HostLink {
 public:
  virtual ~HostLink() = default;

  // Ask Linux to grab the next fresh camera frame for this phase and view
  // and ack it with Controller::onFrameCaptured(seq, phase).
  virtual void requestFrame(uint32_t seq, Phase phase, View view) = 0;
  // A fig has been dropped into a bin.
  virtual void reportSorted(uint32_t seq, Verdict verdict, uint8_t flags) = 0;
  // Asynchronous event (see Event).
  virtual void reportEvent(Event event, uint32_t arg) = 0;
};

}  // namespace afla
