from time import sleep
from gpiozero import Buzzer
from gpiozero.pins.lgpio import LGPIOFactory

GPIO_PIN = 18
GPIO_CHIP = 15


def main() -> None:
    try:
        factory = LGPIOFactory(chip=GPIO_CHIP)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to open gpiochip{GPIO_CHIP} with lgpio. "
            "Check wiring/shorts on GPIO 18, ensure no background script holds the line, "
            "or reboot the Pi and retry."
        ) from exc

    buzzer = Buzzer(GPIO_PIN, pin_factory=factory)
    try:
        buzzer.on()
        sleep(0.5)
        buzzer.off()
        sleep(0.3)
        buzzer.on()
        sleep(0.2)
        buzzer.off()
    finally:
        buzzer.close()
        factory.close()


if __name__ == "__main__":
    main()
