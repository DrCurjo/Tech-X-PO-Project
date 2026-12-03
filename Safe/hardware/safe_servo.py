from time import sleep
import lgpio

DEFAULT_CHIP = 15
DEFAULT_SERVO_PIN = 12  # BCM GPIO 12 (physical pin 32)
DEFAULT_SERVO_FREQ_HZ = 50
DEFAULT_UNLOCKED_PULSE_US = 800
DEFAULT_LOCKED_PULSE_US = 2100
DEFAULT_SETTLE_S = 0.6


class ServoController:
    def __init__(
        self,
        pin: int = DEFAULT_SERVO_PIN,
        chip: int = DEFAULT_CHIP,
        freq_hz: int = DEFAULT_SERVO_FREQ_HZ,
        locked_pulse_us: int = DEFAULT_LOCKED_PULSE_US,
        unlocked_pulse_us: int = DEFAULT_UNLOCKED_PULSE_US,
        settle_s: float = DEFAULT_SETTLE_S,
    ) -> None:
        self.pin = pin
        self.chip = chip
        self.freq_hz = freq_hz
        self.locked_pulse_us = locked_pulse_us
        self.unlocked_pulse_us = unlocked_pulse_us
        self.settle_s = settle_s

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

    def set_pulse_width(
        self,
        pulse_width_us: int,
        settle_s: float | None = None,
        release_after: bool = True,
    ) -> None:
        rc = lgpio.tx_servo(self._handle, self.pin, pulse_width_us, self.freq_hz)
        if rc < 0:
            raise RuntimeError(
                f"Failed to send servo pulse {pulse_width_us} us: {lgpio.error_text(rc)}"
            )

        wait_time = self.settle_s if settle_s is None else settle_s
        if wait_time > 0:
            sleep(wait_time)

        if release_after and pulse_width_us != 0:
            self.stop_signal()

    def unlock(self) -> None:
        self.set_pulse_width(self.unlocked_pulse_us)

    def lock(self) -> None:
        self.set_pulse_width(self.locked_pulse_us)

    def stop_signal(self) -> None:
        rc = lgpio.tx_servo(self._handle, self.pin, 0, self.freq_hz)
        if rc < 0:
            raise RuntimeError(
                f"Failed to stop servo pulse on GPIO {self.pin}: {lgpio.error_text(rc)}"
            )

    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                lgpio.tx_servo(self._handle, self.pin, 0, self.freq_hz)
                lgpio.gpio_free(self._handle, self.pin)
            finally:
                lgpio.gpiochip_close(self._handle)
                self._handle = -1

    def __enter__(self) -> "ServoController":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


if __name__ == "__main__":
    with ServoController() as servo:
        servo.unlock()
        sleep(0.8)
        servo.lock()