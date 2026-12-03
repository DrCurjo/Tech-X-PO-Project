#include <Arduino_RouterBridge.h>

    void onMove(String command) {
      if (command == "stop") {
        digitalWrite(LED_BUILTIN, LOW);
      } else {
        digitalWrite(LED_BUILTIN, HIGH);
      }
    }

    void setup() {
      pinMode(LED_BUILTIN, OUTPUT);
      digitalWrite(LED_BUILTIN, LOW);

      Bridge.begin();
      Bridge.provide("move", onMove);
    }

    void loop() {
    }