// AFLA - MCU sketch for the Arduino UNO Q (STM32U585, Zephyr core).
//
// Real-time side of the fig sorter: belt, LED strobe sequence, tray servo,
// safety interlocks. The decision itself comes from the Linux side over
// Arduino_RouterBridge (see docs/protocol.md).
//
// The logic lives in src/afla/ (portable, unit-tested and also run inside
// the Gazebo simulation). This file only wires it to the real hardware.
#include <Arduino_RouterBridge.h>

#include "pins.h"
#include "src/afla/controller.h"
#include "src/afla/protocol.h"
#include "unoq_hal.h"

using namespace afla;

static UnoQHal g_hal;
static BridgeLink g_link;
static Controller g_ctrl(g_hal, g_link);

// --- RPC handlers (run in loop() thread via provide_safe) -----------------

void rpcCommand(int cmd) { g_ctrl.command(static_cast<Command>(cmd)); }

void rpcFrameDone(int seq, int phase) {
  g_ctrl.onFrameCaptured(static_cast<uint32_t>(seq), static_cast<Phase>(phase));
}

void rpcVerdict(int seq, int verdict) {
  g_ctrl.onVerdict(static_cast<uint32_t>(seq), static_cast<Verdict>(verdict));
}

void rpcHeartbeat() { g_ctrl.onHeartbeat(); }

String rpcStatus() {
  const Counters& c = g_ctrl.counters();
  String s;
  s += static_cast<int>(g_ctrl.state()); s += ',';
  s += static_cast<int>(g_ctrl.fault()); s += ',';
  s += g_ctrl.seq(); s += ',';
  s += g_ctrl.running() ? 1 : 0; s += ',';
  s += c.clean; s += ',';
  s += c.suspicious; s += ',';
  s += c.forced;
  return s;
}

// --- safety interrupts -----------------------------------------------------

void onSafetyEdge() { g_ctrl.emergencyStop(); }

void setup() {
  g_hal.begin();  // outputs safe before anything else

  attachInterrupt(digitalPinToInterrupt(AFLA_PIN_LID), onSafetyEdge, RISING);
  attachInterrupt(digitalPinToInterrupt(AFLA_PIN_ESTOP), onSafetyEdge, RISING);

  Bridge.begin();
  Bridge.provide_safe(AFLA_RPC_COMMAND, rpcCommand);
  Bridge.provide_safe(AFLA_RPC_FRAME_DONE, rpcFrameDone);
  Bridge.provide_safe(AFLA_RPC_VERDICT, rpcVerdict);
  Bridge.provide_safe(AFLA_RPC_HEARTBEAT, rpcHeartbeat);
  Bridge.provide_safe(AFLA_RPC_STATUS, rpcStatus);

  g_ctrl.begin();
}

void loop() { g_ctrl.tick(); }
