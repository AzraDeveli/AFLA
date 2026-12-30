// AFLA - Hal / HostLink implementation for the real Arduino UNO Q.
#pragma once

#include <Arduino.h>

#include "src/afla/hal.h"

namespace afla {

class UnoQHal : public Hal {
 public:
  void begin();
  uint32_t nowMs() override { return millis(); }
  void setBelt(bool run) override;
  void setWhite(uint8_t duty) override;
  void setUv(uint8_t duty) override;
  void setTrayAngle(int16_t deg) override;
  void setArmAngle(int16_t deg) override;
  bool figOnTray() override;
  bool lidClosed() override;
  bool estopActive() override;
  void showStatus(State state, Fault fault) override;
};

// Sends MCU -> Linux notifications through Arduino_RouterBridge.
class BridgeLink : public HostLink {
 public:
  void requestFrame(uint32_t seq, Phase phase, View view) override;
  void reportSorted(uint32_t seq, Verdict verdict, uint8_t flags) override;
  void reportEvent(Event event, uint32_t arg) override;
};

}  // namespace afla
