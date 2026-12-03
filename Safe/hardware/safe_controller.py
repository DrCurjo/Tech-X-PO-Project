from __future__ import annotations

import argparse
from pathlib import Path
import sys
from time import sleep

# Adds the project root (three levels up from Safe/hardware/) to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from Safe.hardware.safe_buzzer import BuzzerController
from Safe.hardware.safe_leds import LEDController
from Safe.hardware.safe_servo import ServoController


# Class to simulate and coordinate safe events across the servo, LEDs, and buzzer
class SafeController:
    # Initializes the safe controller with optional servo, buzzer, and LED controllers
    def __init__(
        self,
        servo: ServoController | None = None,
        buzzer: BuzzerController | None = None,
        leds: LEDController | None = None,
    ) -> None:
        self.servo = servo
        self.buzzer = buzzer
        self.leds = leds
        # Tracks whether the door is currently unlocked so state changes stay consistent
        self.is_unlocked: bool = False

        # Start status LEDs in the default locked state when available
        if self.leds is not None:
            self.leds.set_locked()

    # Simulates a failed sign-in attempt without unlocking the door
    def simulate_failed_signin(self) -> None:
        print("Simulating event: failed signin")
        if self.leds is not None:
            self.leds.flash_error()
        if self.buzzer is not None:
            self.buzzer.mad_sound()

    # Simulates a successful sign-in by flashing green, unlocking the door, and playing the chime
    def simulate_pass_signin(self, force: bool = False) -> None:
        print("Simulating event: pass signin")
        if not self.is_unlocked or force:
            if self.leds is not None:
                self.leds.unlock_sequence()
            if self.servo is not None:
                self.servo.unlock()
            self.is_unlocked = True
            if self.buzzer is not None:
                self.buzzer.happy_sound()

    # Simulates closing and locking the door and returning status cues to locked
    def simulate_door_close(self, force: bool = False) -> None:
        print("Simulating event: door close")
        if self.is_unlocked or force:
            if self.servo is not None:
                self.servo.lock()
            self.is_unlocked = False
            if self.leds is not None:
                self.leds.close_safe()
            if self.buzzer is not None:
                self.buzzer.mad_sound()

    # Runs all three simulated safe events in sequence for end-to-end testing
    def simulate_all_events(self, open_hold_s: float = 1.5, step_pause_s: float = 0.8) -> None:
        self.simulate_failed_signin()
        sleep(step_pause_s)
        self.simulate_pass_signin(force=True)
        sleep(open_hold_s)
        self.simulate_door_close(force=True)


# Parses CLI arguments so individual events or the full simulation can be triggered
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulate safe events on Raspberry Pi.")
    parser.add_argument(
        "event",
        nargs="?",
        default="simulate",
        choices=("failed-signin", "pass-signin", "door-close", "simulate"),
        help="Safe event to simulate (default: simulate all events in sequence)",
    )
    parser.add_argument(
        "--hold-open",
        type=float,
        default=1.5,
        help="Seconds to hold door unlocked between pass-signin and door-close",
    )
    return parser.parse_args()


# Main entry point keeping all hardware controllers open cleanly during simulation
def main() -> None:
    args = parse_args()

    with (
        ServoController() as servo,
        BuzzerController() as buzzer,
        LEDController() as leds,
    ):
        safe = SafeController(servo=servo, buzzer=buzzer, leds=leds)

        if args.event == "failed-signin":
            safe.simulate_failed_signin()
        elif args.event == "pass-signin":
            safe.simulate_pass_signin(force=True)
        elif args.event == "door-close":
            safe.simulate_door_close(force=True)
        else:
            safe.simulate_all_events(open_hold_s=args.hold_open)


if __name__ == "__main__":
    main()
