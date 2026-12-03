from time import sleep
from gpiozero import AngularServo, Device
from gpiozero.pins.lgpio import LGPIOFactory
import re
import subprocess


def find_header_chip(default=15):
    """Find the gpiochip number of the Pi 5 40-pin header (labeled pinctrl-rp1).
    Chip numbers can change between boots, so ask gpiodetect instead of hard-coding."""
    try:
        out = subprocess.run(["gpiodetect"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"gpiochip(\d+)\s+\[pinctrl-rp1\]", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    return default


GPIO_CHIP = find_header_chip()   # the chip labeled pinctrl-rp1 in gpiodetect
print(f'Using gpiochip{GPIO_CHIP}')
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
