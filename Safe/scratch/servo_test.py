from time import sleep
import lgpio

GPIO_CHIP = 15
SERVO_PIN = 12  # BCM GPIO 12 (physical pin 32)
SERVO_FREQ_HZ = 50
PULSE_STEPS_US = (800, 1000, 1200, 1500, 1800, 2000, 2200)
STEP_SETTLE_S = 0.6
PAUSE_BETWEEN_STEPS_S = 0.6


def send_pulse(handle: int, pin: int, pulse_us: int) -> None:
    rc = lgpio.tx_servo(handle, pin, pulse_us, SERVO_FREQ_HZ)
    if rc < 0:
        raise RuntimeError(
            f"tx_servo({pulse_us}) failed on GPIO {pin}: {lgpio.error_text(rc)}"
        )


def main() -> None:
    print(f"Using gpiochip{GPIO_CHIP} on BCM GPIO {SERVO_PIN}")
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
        for pulse_us in PULSE_STEPS_US:
            print(f"Pulse width: {pulse_us} us")
            send_pulse(handle, SERVO_PIN, pulse_us)
            sleep(STEP_SETTLE_S)
            # Stop pulse output between steps to prevent holding against mechanical stops
            send_pulse(handle, SERVO_PIN, 0)
            sleep(PAUSE_BETWEEN_STEPS_S)
    finally:
        try:
            lgpio.tx_servo(handle, SERVO_PIN, 0, SERVO_FREQ_HZ)
            lgpio.gpio_free(handle, SERVO_PIN)
        finally:
            lgpio.gpiochip_close(handle)


if __name__ == "__main__":
    main()