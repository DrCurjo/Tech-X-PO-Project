from time import sleep
import lgpio

GPIO_CHIP = 15
BUZZER_PIN = 18


def tone(handle: int, freq_hz: int, duration_s: float, duty_cycle: float = 50.0) -> None:
    lgpio.tx_pwm(handle, BUZZER_PIN, freq_hz, duty_cycle)
    sleep(duration_s)
    lgpio.tx_pwm(handle, BUZZER_PIN, 0, 0)
    lgpio.gpio_write(handle, BUZZER_PIN, 0)


def main() -> None:
    handle = lgpio.gpiochip_open(GPIO_CHIP)
    if handle < 0:
        raise RuntimeError(f"Failed to open gpiochip{GPIO_CHIP}: {lgpio.error_text(handle)}")

    try:
        lgpio.gpio_claim_output(handle, BUZZER_PIN)
        tone(handle, 1000, 0.35)
        sleep(0.15)
        tone(handle, 1500, 0.20)
    finally:
        try:
            lgpio.tx_pwm(handle, BUZZER_PIN, 0, 0)
            lgpio.gpio_write(handle, BUZZER_PIN, 0)
            lgpio.gpio_free(handle, BUZZER_PIN)
        finally:
            lgpio.gpiochip_close(handle)


if __name__ == "__main__":
    main()
