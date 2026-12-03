
#include <Wire.h>
#include <Adafruit_MotorShield.h>

// Create the Motor Shield object at the default I2C address (0x60)
Adafruit_MotorShield AFMS = Adafruit_MotorShield();

// Motor outputs M1, M2, M3, M4
Adafruit_DCMotor *Motors[] = {
    AFMS.getMotor(1),
    AFMS.getMotor(2),
    AFMS.getMotor(3),
    AFMS.getMotor(4)};

const int MOTOR_COUNT = 4;
const int MOTOR_SPEED = 150;
const int TEST_DURATION = 2000;
const int PAUSE_DURATION = 1000;

void stopMotor(Adafruit_DCMotor *motor)
{
  motor->run(RELEASE);
  motor->setSpeed(0);
}

void testMotor(Adafruit_DCMotor *motor, int motorNumber)
{
  Serial.print("Testing M");
  Serial.print(motorNumber);
  Serial.println(" FORWARD");

  motor->setSpeed(MOTOR_SPEED);
  motor->run(FORWARD);
  delay(TEST_DURATION);

  stopMotor(motor);
  delay(PAUSE_DURATION);

  Serial.print("Testing M");
  Serial.print(motorNumber);
  Serial.println(" BACKWARD");

  motor->setSpeed(MOTOR_SPEED);
  motor->run(BACKWARD);
  delay(TEST_DURATION);

  stopMotor(motor);
  delay(PAUSE_DURATION);
}

void setup()
{
  Serial.begin(115200);
  delay(2000);

  Serial.println("\nAdafruit Motor Shield V2");
  Serial.println("Four Motor Test");

  // Initialize the Motor Shield
  if (!AFMS.begin())
  {
    Serial.println("ERROR: Motor Shield not detected!");
    while (true)
    {
      delay(1000);
    }
  }

  Serial.println("Motor Shield detected!");

  // Ensure all motors are stopped
  for (int i = 0; i < MOTOR_COUNT; i++)
  {
    stopMotor(Motors[i]);
  }

  Serial.println("Starting motor tests...");
}

void loop()
{
  for (int i = 0; i < MOTOR_COUNT; i++)
  {
    testMotor(Motors[i], i + 1);
  }

  Serial.println("All four motors tested. Restarting in 3 seconds...");
  delay(3000);
}
