// Bench test: LED driver PWM input or D4184 MOSFET module on D6.
// Output stays off until a key arrives and turns off again after 5 s.
#include <Arduino_RouterBridge.h>
#include "pins.h"

uint32_t g_on_since = 0;
bool g_on = false;

void setDuty(int percent) {
  analogWrite(AFLA_PIN_WHITE_PWM, 255 * percent / 100);
  g_on = percent > 0;
  g_on_since = millis();
  Monitor.print("D6 = %");
  Monitor.println(percent);
}

void setup() {
  pinMode(AFLA_PIN_WHITE_PWM, OUTPUT);
  analogWrite(AFLA_PIN_WHITE_PWM, 0);
  Monitor.begin();
  Monitor.println("1 = %25, 2 = %50, 3 = %100, 0 = kapat (sonra Enter)");
}

void loop() {
  if (g_on && millis() - g_on_since >= 5000) setDuty(0);
  if (Monitor.available()) {
    switch (Monitor.read()) {
      case '0': setDuty(0); break;
      case '1': setDuty(25); break;
      case '2': setDuty(50); break;
      case '3': setDuty(100); break;
    }
  }
  delay(20);
}
