from time import sleep
import lgpio

GPIO_CHIP = 15
SERVO_PIN = 12  # Change to your actual BCM GPIO pin


def main() -> None:
    handle = lgpio.gpiochip_open(GPIO_CHIP)
    if handle < 0:
        raise RuntimeError(
            f"Failed to open gpiochip{GPIO_CHIP}: {lgpio.error_text(handle)}"
        )

    rc = lgpio.gpio_claim_output(handle, SERVO_PIN)
    if rc < 0:
        lgpio.gpiochip_close(handle)
        raise RuntimeError(
            f"Failed to claim GPIO {SERVO_PIN}: {lgpio.error_text(rc)}"
        )

    try:
        for pulse_us in (1000, 1500, 2000, 1500, 1000):
            print(f"Setting pulse width: {pulse_us} us")
            rc_pwm = lgpio.tx_servo(handle, SERVO_PIN, pulse_us)
            if rc_pwm < 0:
                raise RuntimeError(
                    f"tx_servo({pulse_us}) failed: {lgpio.error_text(rc_pwm)}"
                )
            sleep(1.2)
    finally:
        try:
            lgpio.tx_servo(handle, SERVO_PIN, 0)
            lgpio.gpio_free(handle, SERVO_PIN)
        finally:
            lgpio.gpiochip_close(handle)


if __name__ == "__main__":
    main()