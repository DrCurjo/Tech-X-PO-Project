
#include <Arduino_RouterBridge.h>
#include <Wire.h>
#include <Adafruit_MotorShield.h>

Adafruit_MotorShield motorShield =
    Adafruit_MotorShield();

Adafruit_DCMotor *leftFront =
    motorShield.getMotor(1);

Adafruit_DCMotor *leftRear =
    motorShield.getMotor(2);

Adafruit_DCMotor *rightFront =
    motorShield.getMotor(3);

Adafruit_DCMotor *rightRear =
    motorShield.getMotor(4);

unsigned long lastCommand = 0;

const unsigned long MOTOR_TIMEOUT = 500;

void stopMotors() {
    leftFront->run(RELEASE);
    leftRear->run(RELEASE);
    rightFront->run(RELEASE);
    rightRear->run(RELEASE);
}

void setSide(
    Adafruit_DCMotor *motor1,
    Adafruit_DCMotor *motor2,
    int speedValue
) {
    speedValue = constrain(speedValue, -255, 255);

    motor1->setSpeed(abs(speedValue));
    motor2->setSpeed(abs(speedValue));

    if (speedValue > 0) {
        motor1->run(FORWARD);
        motor2->run(FORWARD);
    }
    else if (speedValue < 0) {
        motor1->run(BACKWARD);
        motor2->run(BACKWARD);
    }
    else {
        motor1->run(RELEASE);
        motor2->run(RELEASE);
    }
}

// Called from Linux Python through Bridge.
void set_motor_command(int left, int right) {
    left = constrain(left, -255, 255);
    right = constrain(right, -255, 255);

    setSide(leftFront, leftRear, left);
    setSide(rightFront, rightRear, right);

    lastCommand = millis();
}

void setup() {
    Serial.begin(115200);

    motorShield.begin();

    stopMotors();

    Bridge.begin();

    // Safe because the callback executes in loop context.
    Bridge.provide_safe(
        "set_motor_command",
        set_motor_command
    );
}

void loop() {
    // Fail-safe: stop if commands stop arriving.
    if (millis() - lastCommand > MOTOR_TIMEOUT) {
        stopMotors();
    }

    delay(10);
}
