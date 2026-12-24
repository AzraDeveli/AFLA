// Bench test: 12 V belt motor on L298N channel A (ENA D5, IN1 D7, IN2 D8).
// Motor stays off until a key arrives and stops by itself after 3 s.
#include <Arduino_RouterBridge.h>
#include "pins.h"

uint32_t g_started = 0;
bool g_running = false;

void drive(int in1, int in2, int duty, const char* label) {
  analogWrite(AFLA_PIN_BELT_EN, 0);
  digitalWrite(AFLA_PIN_BELT_IN1, in1);
  digitalWrite(AFLA_PIN_BELT_IN2, in2);
  if (duty > 0) delay(300);  // let the motor coast before a possible reversal
  analogWrite(AFLA_PIN_BELT_EN, duty);
  g_running = duty > 0;
  g_started = millis();
  Monitor.println(label);
}

void setup() {
  pinMode(AFLA_PIN_BELT_EN, OUTPUT);
  pinMode(AFLA_PIN_BELT_IN1, OUTPUT);
  pinMode(AFLA_PIN_BELT_IN2, OUTPUT);
  analogWrite(AFLA_PIN_BELT_EN, 0);
  digitalWrite(AFLA_PIN_BELT_IN1, LOW);
  digitalWrite(AFLA_PIN_BELT_IN2, LOW);
  Monitor.begin();
  Monitor.println("1 = ileri, 2 = geri, 3 = ileri yavas, 0 = dur (sonra Enter)");
}

void loop() {
  if (g_running && millis() - g_started >= 3000) drive(LOW, LOW, 0, "Durdu");
  if (Monitor.available()) {
    switch (Monitor.read()) {
      case '0': drive(LOW, LOW, 0, "Durdu"); break;
      case '1': drive(HIGH, LOW, AFLA_BELT_DUTY, "Ileri"); break;
      case '2': drive(LOW, HIGH, AFLA_BELT_DUTY, "Geri"); break;
      case '3': drive(HIGH, LOW, 120, "Ileri yavas"); break;
    }
  }
  delay(20);
}
