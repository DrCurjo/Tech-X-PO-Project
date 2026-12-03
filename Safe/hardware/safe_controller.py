import argparse
import sys
from pathlib import Path
from time import sleep
import lgpio

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from Safe.hardware.safe_servo import DEFAULT_CHIP, ServoController

DEFAULT_RED_LED_PIN = 17
DEFAULT_GREEN_LED_PIN = 27
DEFAULT_BUZZER_PIN = 18
DEFAULT_AUTO_CLOSE_S = 7.0


class BuzzerController:
    def __init__(self, pin: int = DEFAULT_BUZZER_PIN, chip: int = DEFAULT_CHIP) -> None:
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

    def happy_sound(self) -> None:
        self.tone(784, 0.09, pause_after_s=0.03)   # G5
        self.tone(988, 0.09, pause_after_s=0.03)   # B5
        self.tone(1319, 0.18, pause_after_s=0.0)   # E6

    def mad_sound(self) -> None:
        self.tone(240, 0.22, duty_cycle=60.0, pause_after_s=0.08)
        self.tone(180, 0.30, duty_cycle=60.0, pause_after_s=0.0)

    def close_sound(self) -> None:
        self.tone(523, 0.08, pause_after_s=0.02)   # C5
        self.tone(392, 0.12, pause_after_s=0.0)   # G4

    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                lgpio.tx_pwm(self._handle, self.pin, 1000, 0)
                lgpio.gpio_write(self._handle, self.pin, 0)
                lgpio.gpio_free(self._handle, self.pin)
            finally:
                lgpio.gpiochip_close(self._handle)
                self._handle = -1

    def __enter__(self) -> "BuzzerController":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


class SafeHardwareController:
    def __init__(
        self,
        chip: int = DEFAULT_CHIP,
        red_led_pin: int = DEFAULT_RED_LED_PIN,
        green_led_pin: int = DEFAULT_GREEN_LED_PIN,
        buzzer_pin: int = DEFAULT_BUZZER_PIN,
        auto_close_s: float = DEFAULT_AUTO_CLOSE_S,
        servo: ServoController | None = None,
        buzzer: BuzzerController | None = None,
    ) -> None:
        self.chip = chip
        self.red_led_pin = red_led_pin
        self.green_led_pin = green_led_pin
        self.buzzer_pin = buzzer_pin
        self.auto_close_s = max(0.0, auto_close_s)

        self._owns_servo = servo is None
        self.servo = servo if servo is not None else ServoController(chip=chip)

        self._owns_buzzer = buzzer is None
        if buzzer is not None:
            self.buzzer = buzzer
        elif buzzer_pin is not None:
            self.buzzer = BuzzerController(pin=buzzer_pin, chip=chip)
        else:
            self.buzzer = None

        self._handle = lgpio.gpiochip_open(self.chip)
        if self._handle < 0:
            self._close_subcontrollers()
            raise RuntimeError(
                f"Failed to open gpiochip{self.chip}: {lgpio.error_text(self._handle)}"
            )

        self._claimed_pins: list[int] = []
        for pin in (self.red_led_pin, self.green_led_pin):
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

    def set_leds(self, *, red: bool = False, green: bool = False) -> None:
        self._write_pin(self.red_led_pin, 1 if red else 0)
        self._write_pin(self.green_led_pin, 1 if green else 0)

    def pass_signin(
        self,
        auto_close: bool = True,
        auto_close_s: float | None = None,
    ) -> None:
        close_delay = self.auto_close_s if auto_close_s is None else max(0.0, auto_close_s)
        self.set_leds(red=False, green=True)
        if self.buzzer is not None:
            self.buzzer.happy_sound()
        self.servo.unlock()
        if auto_close:
            if close_delay > 0:
                sleep(close_delay)
            self.door_close()

    def failed_signin(self) -> None:
        self.set_leds(red=True, green=False)
        if self.buzzer is not None:
            self.buzzer.mad_sound()

    def door_close(self) -> None:
        self.set_leds(red=True, green=False)
        self.servo.lock()
        if self.buzzer is not None:
            self.buzzer.close_sound()

    def simulate(self) -> None:
        self.failed_signin()
        sleep(0.5)
        self.pass_signin(auto_close=True)

    def _close_subcontrollers(self) -> None:
        if getattr(self, "_owns_buzzer", False) and getattr(self, "buzzer", None) is not None:
            try:
                self.buzzer.close()
            except Exception:
                pass
        if getattr(self, "_owns_servo", False) and getattr(self, "servo", None) is not None:
            try:
                self.servo.close()
            except Exception:
                pass

    def close(self) -> None:
        try:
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
            self._close_subcontrollers()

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
    parser.add_argument(
        "--auto-close-s",
        type=float,
        default=DEFAULT_AUTO_CLOSE_S,
        help="Seconds to wait after unlocking before auto-closing",
    )
    parser.add_argument(
        "--no-auto-close",
        action="store_true",
        help="Leave the door open after pass-signin instead of auto-closing",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    with SafeHardwareController(
        red_led_pin=args.red_led,
        green_led_pin=args.green_led,
        buzzer_pin=args.buzzer,
        auto_close_s=args.auto_close_s,
    ) as controller:
        if args.action == "pass-signin":
            controller.pass_signin(
                auto_close=not args.no_auto_close,
                auto_close_s=args.auto_close_s,
            )
        elif args.action == "failed-signin":
            controller.failed_signin()
        elif args.action == "door-close":
            controller.door_close()
        else:
            controller.simulate()
