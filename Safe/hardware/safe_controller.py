import argparse
from time import sleep
import lgpio

from Safe.hardware.safe_servo import DEFAULT_CHIP, ServoController

DEFAULT_RED_LED_PIN = 17
DEFAULT_GREEN_LED_PIN = 27
DEFAULT_BUZZER_PIN = 22
DEFAULT_BUZZER_FREQ_HZ = 2000
DEFAULT_BUZZER_DUTY_PCT = 50.0
DEFAULT_HOLD_OPEN_S = 2.0


class SafeHardwareController:
    def __init__(
        self,
        chip: int = DEFAULT_CHIP,
        red_led_pin: int = DEFAULT_RED_LED_PIN,
        green_led_pin: int = DEFAULT_GREEN_LED_PIN,
        buzzer_pin: int = DEFAULT_BUZZER_PIN,
        buzzer_freq_hz: float = DEFAULT_BUZZER_FREQ_HZ,
        buzzer_duty_pct: float = DEFAULT_BUZZER_DUTY_PCT,
        hold_open_s: float = DEFAULT_HOLD_OPEN_S,
        servo: ServoController | None = None,
    ) -> None:
        self.chip = chip
        self.red_led_pin = red_led_pin
        self.green_led_pin = green_led_pin
        self.buzzer_pin = buzzer_pin
        self.buzzer_freq_hz = max(0.0, float(buzzer_freq_hz))
        self.buzzer_duty_pct = max(0.0, min(100.0, float(buzzer_duty_pct)))
        self.hold_open_s = max(0.0, hold_open_s)

        self._owns_servo = servo is None
        self.servo = servo if servo is not None else ServoController(chip=chip)

        self._handle = lgpio.gpiochip_open(self.chip)
        if self._handle < 0:
            if self._owns_servo:
                self.servo.close()
            raise RuntimeError(
                f"Failed to open gpiochip{self.chip}: {lgpio.error_text(self._handle)}"
            )

        self._claimed_pins: list[int] = []
        for pin in (self.red_led_pin, self.green_led_pin, self.buzzer_pin):
            if pin is not None:
                rc = lgpio.gpio_claim_output(self._handle, pin, 0)
                if rc < 0:
                    self.close()
                    raise RuntimeError(
                        f"Failed to claim GPIO {pin}: {lgpio.error_text(rc)}"
                    )
                self._claimed_pins.append(pin)

    def _write_pin(self, pin: int | None, level: int) -> None:
        if pin is None:
            return
        rc = lgpio.gpio_write(self._handle, pin, 1 if level else 0)
        if rc < 0:
            raise RuntimeError(
                f"Failed to write {level} to GPIO {pin}: {lgpio.error_text(rc)}"
            )

    def _set_buzzer_active(self, active: bool, freq_hz: float | None = None) -> None:
        if self.buzzer_pin is None:
            return
        tone_hz = self.buzzer_freq_hz if freq_hz is None else max(0.0, float(freq_hz))
        if not active:
            if tone_hz > 0:
                rc = lgpio.tx_pwm(self._handle, self.buzzer_pin, tone_hz, 0)
            else:
                rc = lgpio.gpio_write(self._handle, self.buzzer_pin, 0)
            if rc < 0:
                raise RuntimeError(
                    f"Failed to silence buzzer on GPIO {self.buzzer_pin}: {lgpio.error_text(rc)}"
                )
            return

        if tone_hz > 0:
            rc = lgpio.tx_pwm(self._handle, self.buzzer_pin, tone_hz, self.buzzer_duty_pct)
        else:
            rc = lgpio.gpio_write(self._handle, self.buzzer_pin, 1)
        if rc < 0:
            raise RuntimeError(
                f"Failed to drive buzzer on GPIO {self.buzzer_pin}: {lgpio.error_text(rc)}"
            )

    def set_leds(self, *, red: bool = False, green: bool = False) -> None:
        self._write_pin(self.red_led_pin, 1 if red else 0)
        self._write_pin(self.green_led_pin, 1 if green else 0)

    def beep(
        self,
        duration_s: float = 0.12,
        repeat: int = 1,
        gap_s: float = 0.08,
        freq_hz: float | None = None,
    ) -> None:
        if self.buzzer_pin is None:
            return
        for idx in range(max(1, repeat)):
            self._set_buzzer_active(True, freq_hz=freq_hz)
            sleep(max(0.0, duration_s))
            self._set_buzzer_active(False, freq_hz=freq_hz)
            if idx < repeat - 1 and gap_s > 0:
                sleep(gap_s)

    def pass_signin(self, hold_open_s: float | None = None) -> None:
        wait_open = self.hold_open_s if hold_open_s is None else max(0.0, hold_open_s)
        self.set_leds(red=False, green=True)
        self.beep(duration_s=0.12, repeat=1, freq_hz=2200)
        self.servo.unlock()
        if wait_open > 0:
            sleep(wait_open)

    def failed_signin(self) -> None:
        self.set_leds(red=True, green=False)
        self.beep(duration_s=0.18, repeat=2, gap_s=0.1, freq_hz=900)

    def door_close(self) -> None:
        self.set_leds(red=True, green=False)
        self.servo.lock()
        self.beep(duration_s=0.10, repeat=1, freq_hz=1500)

    def simulate(self) -> None:
        self.failed_signin()
        sleep(0.5)
        self.pass_signin()
        self.door_close()

    def close(self) -> None:
        try:
            if getattr(self, "_handle", None) is not None and self._handle >= 0 and self.buzzer_pin is not None:
                try:
                    self._set_buzzer_active(False)
                except Exception:
                    pass
            for pin in getattr(self, "_claimed_pins", []):
                try:
                    lgpio.gpio_write(self._handle, pin, 0)
                    lgpio.gpio_free(self._handle, pin)
                except Exception:
                    pass
            self._claimed_pins = []
        finally:
            if getattr(self, "_handle", None) is not None and self._handle >= 0:
                try:
                    lgpio.gpiochip_close(self._handle)
                finally:
                    self._handle = -1
            if getattr(self, "_owns_servo", False) and getattr(self, "servo", None) is not None:
                self.servo.close()

    def __enter__(self) -> "SafeHardwareController":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Safe hardware controller")
    parser.add_argument(
        "action",
        nargs="?",
        default="simulate",
        choices=["simulate", "pass-signin", "failed-signin", "door-close"],
        help="Hardware action to run",
    )
    parser.add_argument("--red-led", type=int, default=DEFAULT_RED_LED_PIN)
    parser.add_argument("--green-led", type=int, default=DEFAULT_GREEN_LED_PIN)
    parser.add_argument("--buzzer", type=int, default=DEFAULT_BUZZER_PIN)
    parser.add_argument("--buzzer-freq", type=float, default=DEFAULT_BUZZER_FREQ_HZ)
    parser.add_argument("--hold-open", type=float, default=DEFAULT_HOLD_OPEN_S)
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    with SafeHardwareController(
        red_led_pin=args.red_led,
        green_led_pin=args.green_led,
        buzzer_pin=args.buzzer,
        buzzer_freq_hz=args.buzzer_freq,
        hold_open_s=args.hold_open,
    ) as controller:
        if args.action == "pass-signin":
            controller.pass_signin()
        elif args.action == "failed-signin":
            controller.failed_signin()
        elif args.action == "door-close":
            controller.door_close()
        else:
            controller.simulate()