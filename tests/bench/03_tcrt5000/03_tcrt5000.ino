// Bench test: KY-033 (TCRT5000) line sensor, digital output on D12.
#include <Arduino_RouterBridge.h>

constexpr int kPin = 12;  // spare pin, not used by the AFLA firmware

void setup() {
  pinMode(kPin, INPUT);
  Monitor.begin();
}

void loop() {
  Monitor.println(digitalRead(kPin) == LOW ? "D12 = LOW" : "D12 = HIGH");
  delay(200);
}
