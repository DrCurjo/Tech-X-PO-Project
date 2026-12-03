from time import sleep
from gpiozero import AngularServo, Device
from gpiozero.pins.lgpio import LGPIOFactory

GPIO_CHIP = 15   # gpiodetect shows the 40-pin header on gpiochip15 (pinctrl-rp1)
SERVO_PIN = 18   # GPIO 18 = physical pin 12 (lock servo)

Device.pin_factory = LGPIOFactory(chip=GPIO_CHIP)

servo = AngularServo(SERVO_PIN, min_angle=0, max_angle=180,
                     min_pulse_width=0.0005, max_pulse_width=0.0024)


def main() -> None:
    try:
        for angle in (0, 90, 180, 90, 0):
            print(f"Moving to {angle} degrees")
            servo.angle = angle
            sleep(1.5)
    finally:
        servo.detach()   # stop the signal so the servo relaxes
        servo.close()


if __name__ == "__main__":
    main()