from time import sleep
import lgpio

DEFAULT_CHIP = 15
DEFAULT_SERVO_PIN = 12  # BCM GPIO 12 (physical pin 32)
DEFAULT_SERVO_FREQ_HZ = 50
DEFAULT_UNLOCKED_PULSE_US = 1500
DEFAULT_LOCKED_PULSE_US = 2100
DEFAULT_SETTLE_S = 0.6
DEFAULT_LOCK_SETTLE_S = 1.2
DEFAULT_STEP_US = 50
DEFAULT_STEP_DELAY_S = 0.04
DEFAULT_LOCK_STEP_US = 25
DEFAULT_LOCK_STEP_DELAY_S = 0.05


class ServoController:
    def __init__(
        self,
        pin: int = DEFAULT_SERVO_PIN,
        chip: int = DEFAULT_CHIP,
        freq_hz: int = DEFAULT_SERVO_FREQ_HZ,
        locked_pulse_us: int = DEFAULT_LOCKED_PULSE_US,
        unlocked_pulse_us: int = DEFAULT_UNLOCKED_PULSE_US,
        settle_s: float = DEFAULT_SETTLE_S,
        lock_settle_s: float = DEFAULT_LOCK_SETTLE_S,
        step_us: int = DEFAULT_STEP_US,
        step_delay_s: float = DEFAULT_STEP_DELAY_S,
        lock_step_us: int = DEFAULT_LOCK_STEP_US,
        lock_step_delay_s: float = DEFAULT_LOCK_STEP_DELAY_S,
    ) -> None:
        self.pin = pin
        self.chip = chip
        self.freq_hz = freq_hz
        self.locked_pulse_us = locked_pulse_us
        self.unlocked_pulse_us = unlocked_pulse_us
        self.settle_s = settle_s
        self.lock_settle_s = lock_settle_s
        self.step_us = max(1, abs(step_us))
        self.step_delay_s = max(0.0, step_delay_s)
        self.lock_step_us = max(1, abs(lock_step_us))
        self.lock_step_delay_s = max(0.0, lock_step_delay_s)
        self._current_pulse_us: int | None = None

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

    def _send_servo_pulse(self, pulse_width_us: int) -> None:
        rc = lgpio.tx_servo(self._handle, self.pin, pulse_width_us, self.freq_hz)
        if rc < 0:
            raise RuntimeError(
                f"Failed to send servo pulse {pulse_width_us} us: {lgpio.error_text(rc)}"
            )
        self._current_pulse_us = pulse_width_us

    def set_pulse_width(
        self,
        pulse_width_us: int,
        settle_s: float | None = None,
        release_after: bool = True,
        smooth: bool = True,
        step_us: int | None = None,
        step_delay_s: float | None = None,
    ) -> None:
        step = self.step_us if step_us is None else max(1, abs(step_us))
        delay = self.step_delay_s if step_delay_s is None else max(0.0, step_delay_s)

        if smooth and self._current_pulse_us is not None and self._current_pulse_us != pulse_width_us:
            start = self._current_pulse_us
            direction = 1 if pulse_width_us > start else -1
            for current in range(start + direction * step, pulse_width_us, direction * step):
                self._send_servo_pulse(current)
                if delay > 0:
                    sleep(delay)

        self._send_servo_pulse(pulse_width_us)

        wait_time = self.settle_s if settle_s is None else settle_s
        if wait_time > 0:
            sleep(wait_time)

        if release_after:
            self.stop_signal()

    def unlock(self, smooth: bool = True) -> None:
        self.set_pulse_width(
            self.unlocked_pulse_us,
            settle_s=self.settle_s,
            release_after=True,
            smooth=smooth,
        )

    def lock(self, smooth: bool = True) -> None:
        self.set_pulse_width(
            self.locked_pulse_us,
            settle_s=self.lock_settle_s,
            release_after=False,
            smooth=smooth,
            step_us=self.lock_step_us,
            step_delay_s=self.lock_step_delay_s,
        )

    def stop_signal(self) -> None:
        # Duty cycle 0 turns off PWM cleanly without triggering tx_servo pulse-width validation
        rc = lgpio.tx_pwm(self._handle, self.pin, self.freq_hz, 0)
        if rc < 0:
            raise RuntimeError(
                f"Failed to stop PWM on GPIO {self.pin}: {lgpio.error_text(rc)}"
            )

    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                lgpio.tx_pwm(self._handle, self.pin, self.freq_hz, 0)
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
        servo.lock()
        sleep(0.5)
        servo.unlock()
        sleep(0.8)
        servo.lock()