#include "unoq_hal.h"

#include <Arduino_RouterBridge.h>

#include "pins.h"

#ifndef AFLA_SERVO_USE_LIB
#define AFLA_SERVO_USE_LIB 1
#endif
#if AFLA_SERVO_USE_LIB
#include <Servo.h>
#endif
#include "src/afla/protocol.h"

void aflaShowMatrix(afla::State state, afla::Fault fault);

namespace afla {

namespace {

// Tray and camera-arm servos (MG996R): 500..2500 us pulse = 0..180 deg.
//   AFLA_SERVO_USE_LIB=1 (default): Arduino Servo library (hardware timer,
//     keeps the 50 Hz pulse train running while loop() is busy).
//   AFLA_SERVO_USE_LIB=0: drive the pin with analogWrite(); only correct if
//     the core's PWM on the servo pins runs at 50 Hz (see
//     docs/hardware.md, "Servo PWM").
constexpr int kServoMinUs = 500;
constexpr int kServoMaxUs = 2500;
constexpr int kPwmResolutionBits = 12;
constexpr uint32_t kPwmMax = (1u << kPwmResolutionBits) - 1;

#if AFLA_SERVO_USE_LIB
Servo g_tray_servo, g_arm_servo;
#endif

void writeServo(int pin, int16_t deg) {
  if (deg < 0) deg = 0;
  if (deg > 180) deg = 180;
  const int us = kServoMinUs + (kServoMaxUs - kServoMinUs) * deg / 180;
#if AFLA_SERVO_USE_LIB
  (pin == AFLA_PIN_ARM_SERVO ? g_arm_servo : g_tray_servo).writeMicroseconds(us);
#else
  constexpr uint32_t kServoPeriodUs = 20000;
  analogWrite(pin, static_cast<int>(us * kPwmMax / kServoPeriodUs));
#endif
}

}  // namespace

void UnoQHal::begin() {
  pinMode(AFLA_PIN_BELT_EN, OUTPUT);
  pinMode(AFLA_PIN_BELT_IN1, OUTPUT);
  pinMode(AFLA_PIN_BELT_IN2, OUTPUT);
  pinMode(AFLA_PIN_WHITE_PWM, OUTPUT);
  pinMode(AFLA_PIN_UV_PWM, OUTPUT);
  pinMode(AFLA_PIN_TRAY_SERVO, OUTPUT);
  pinMode(AFLA_PIN_ARM_SERVO, OUTPUT);
  pinMode(AFLA_PIN_FIG_IR, INPUT_PULLUP);
  pinMode(AFLA_PIN_LID, INPUT_PULLUP);
  pinMode(AFLA_PIN_ESTOP, INPUT_PULLUP);

  // Outputs low before anything else.
  analogWrite(AFLA_PIN_UV_PWM, 0);
  analogWrite(AFLA_PIN_WHITE_PWM, 0);
  analogWrite(AFLA_PIN_BELT_EN, 0);
  digitalWrite(AFLA_PIN_BELT_IN1, LOW);
  digitalWrite(AFLA_PIN_BELT_IN2, LOW);

  analogWriteResolution(kPwmResolutionBits);
#if AFLA_SERVO_USE_LIB
  g_tray_servo.attach(AFLA_PIN_TRAY_SERVO, kServoMinUs, kServoMaxUs);
  g_arm_servo.attach(AFLA_PIN_ARM_SERVO, kServoMinUs, kServoMaxUs);
#endif
  setTrayAngle(90);
  setArmAngle(0);
}

static inline int scale8(uint8_t duty) {
  return static_cast<int>(static_cast<uint32_t>(duty) * kPwmMax / 255u);
}

void UnoQHal::setBelt(bool run) {
  digitalWrite(AFLA_PIN_BELT_IN1, run ? HIGH : LOW);
  digitalWrite(AFLA_PIN_BELT_IN2, LOW);
  analogWrite(AFLA_PIN_BELT_EN, run ? scale8(AFLA_BELT_DUTY) : 0);
}

void UnoQHal::setWhite(uint8_t duty) { analogWrite(AFLA_PIN_WHITE_PWM, scale8(duty)); }

void UnoQHal::setUv(uint8_t duty) { analogWrite(AFLA_PIN_UV_PWM, scale8(duty)); }

void UnoQHal::setTrayAngle(int16_t deg) { writeServo(AFLA_PIN_TRAY_SERVO, deg); }

void UnoQHal::setArmAngle(int16_t deg) { writeServo(AFLA_PIN_ARM_SERVO, deg); }

bool UnoQHal::figOnTray() { return digitalRead(AFLA_PIN_FIG_IR) == LOW; }

bool UnoQHal::lidClosed() { return digitalRead(AFLA_PIN_LID) == LOW; }

// NC contact: an open circuit (button pressed OR wire cut) reads HIGH, so a
// broken e-stop wire also stops the machine.
bool UnoQHal::estopActive() { return digitalRead(AFLA_PIN_ESTOP) == HIGH; }

void UnoQHal::showStatus(State state, Fault fault) {
  aflaShowMatrix(state, fault);  // status_matrix.cpp
}

void BridgeLink::requestFrame(uint32_t seq, Phase phase, View view) {
  Bridge.notify(AFLA_RPC_CAPTURE, static_cast<int>(seq), static_cast<int>(phase),
                static_cast<int>(view));
}

void BridgeLink::reportSorted(uint32_t seq, Verdict verdict, uint8_t flags) {
  Bridge.notify(AFLA_RPC_SORTED, static_cast<int>(seq), static_cast<int>(verdict),
                static_cast<int>(flags));
}

void BridgeLink::reportEvent(Event event, uint32_t arg) {
  Bridge.notify(AFLA_RPC_EVENT, static_cast<int>(event), static_cast<int>(arg));
}

}  // namespace afla
