from time import sleep
import lgpio

DEFAULT_CHIP = 15
DEFAULT_PIN = 18


class BuzzerController:
    def __init__(self, pin: int = DEFAULT_PIN, chip: int = DEFAULT_CHIP) -> None:
        self.pin = pin
        self.chip = chip
        self._handle = lgpio.gpiochip_open(self.chip)
        if self._handle < 0:
            raise RuntimeError(
                f"Failed to open gpiochip{self.chip}: {lgpio.error_text(self._handle)}"
            )
        rc = lgpio.gpio_claim_output(self._handle, self.pin)
        if rc < 0:
            lgpio.gpiochip_close(self._handle)
            raise RuntimeError(
                f"Failed to claim GPIO {self.pin}: {lgpio.error_text(rc)}"
            )

    def tone(
        self,
        freq_hz: int,
        duration_s: float,
        duty_cycle: float = 50.0,
        pause_after_s: float = 0.0,
    ) -> None:
        lgpio.tx_pwm(self._handle, self.pin, freq_hz, duty_cycle)
        try:
            sleep(duration_s)
        finally:
            lgpio.tx_pwm(self._handle, self.pin, freq_hz, 0)
            lgpio.gpio_write(self._handle, self.pin, 0)
        if pause_after_s > 0:
            sleep(pause_after_s)

    def unlock_cue(self) -> None:
        self.tone(1000, 0.15, pause_after_s=0.08)
        self.tone(1500, 0.20)

    def error_cue(self) -> None:
        self.tone(400, 0.25, pause_after_s=0.10)
        self.tone(400, 0.25)

    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                lgpio.tx_pwm(self._handle, self.pin, 0, 0)
                lgpio.gpio_write(self._handle, self.pin, 0)
                lgpio.gpio_free(self._handle, self.pin)
            finally:
                lgpio.gpiochip_close(self._handle)
                self._handle = -1

    def __enter__(self) -> "BuzzerController":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


if __name__ == "__main__":
    with BuzzerController() as buzzer:
        buzzer.unlock_cue()
        sleep(0.25)
        buzzer.error_cue()
