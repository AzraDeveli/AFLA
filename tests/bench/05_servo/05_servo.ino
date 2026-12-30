// Bench test: one servo (MG90S or MG996R) with its signal wire on D10.
// No pulses are sent until a key arrives, so nothing moves at power-up.
#include <Arduino_RouterBridge.h>
#include <Servo.h>
#include "pins.h"

Servo g_servo;
bool g_attached = false;

void moveTo(int deg) {
  if (!g_attached) {
    g_servo.attach(AFLA_PIN_TRAY_SERVO, 500, 2500);  // same range as unoq_hal.cpp
    g_attached = true;
  }
  g_servo.writeMicroseconds(500 + 2000 * deg / 180);
  Monitor.print("Hedef aci: ");
  Monitor.println(deg);
}

void setup() {
  Monitor.begin();
  Monitor.println("1 = 45, 2 = 90, 3 = 135, 4 = 0, 5 = 180 derece (sonra Enter)");
}

void loop() {
  if (Monitor.available()) {
    switch (Monitor.read()) {
      case '1': moveTo(45); break;
      case '2': moveTo(90); break;
      case '3': moveTo(135); break;
      case '4': moveTo(0); break;
      case '5': moveTo(180); break;
    }
  }
  delay(20);
}
