// Bench test: lid micro switch (C-168) on D3 and e-stop NC contact on D4.
#include <Arduino_RouterBridge.h>
#include "pins.h"

void setup() {
  pinMode(AFLA_PIN_LID, INPUT_PULLUP);
  pinMode(AFLA_PIN_ESTOP, INPUT_PULLUP);
  Monitor.begin();
}

void loop() {
  const bool lid_closed = digitalRead(AFLA_PIN_LID) == LOW;
  const bool estop = digitalRead(AFLA_PIN_ESTOP) == HIGH;
  Monitor.print(lid_closed ? "Kapak: KAPALI (basili)  | " : "Kapak: ACIK             | ");
  Monitor.println(estop ? "Acil stop: BASILI / KABLO YOK" : "Acil stop: normal");
  delay(300);
}
