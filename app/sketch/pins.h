// AFLA - Arduino UNO Q pin map (MCU side, STM32U585).
//
// See docs/hardware.md for the wiring diagram and component list.
#pragma once

// Belt: 12 V 40 RPM gear motor through an L298N channel A.
#define AFLA_PIN_BELT_EN 5    // PWM -> L298N ENA (speed)
#define AFLA_PIN_BELT_IN1 7   // L298N IN1
#define AFLA_PIN_BELT_IN2 8   // L298N IN2

// LEDs: constant-current drivers with PWM dimming input (or D4184 MOSFET).
#define AFLA_PIN_WHITE_PWM 6  // white 3 W LED driver PWM
#define AFLA_PIN_UV_PWM 9     // 365 nm UV-A LED driver PWM

// Tray: MG996R servo.
#define AFLA_PIN_TRAY_SERVO 10
// Camera arm (camera + LEDs + IR, swings under the mica tray): MG996R servo.
#define AFLA_PIN_ARM_SERVO 11

// Sensors / safety inputs (all with INPUT_PULLUP).
#define AFLA_PIN_FIG_IR 2     // E18-D80NK, NPN open collector, LOW = object
#define AFLA_PIN_LID 3        // micro switch to GND, LOW = lid closed
#define AFLA_PIN_ESTOP 4      // e-stop NC contact to GND, HIGH = pressed / wire cut

// Belt speed (0-255) while feeding.
#define AFLA_BELT_DUTY 200
