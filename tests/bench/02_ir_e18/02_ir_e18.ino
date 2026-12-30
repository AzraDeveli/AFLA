// Bench test: E18-D80NK IR sensor on D2 (LOW = object).
#include <Arduino_RouterBridge.h>
#include "pins.h"

void setup() {
  // External 4.7k to 3.3 V, no internal pull-up: some E18 units pull their
  // output to 5 V, and STM32 pins only tolerate 5 V with the pull-up off.
  pinMode(AFLA_PIN_FIG_IR, INPUT);
  Monitor.begin();
}

void loop() {
  Monitor.println(digitalRead(AFLA_PIN_FIG_IR) == LOW ? "CISIM VAR" : "bos");
  delay(200);
}
