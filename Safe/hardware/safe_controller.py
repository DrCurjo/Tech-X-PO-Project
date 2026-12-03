from __future__ import annotations

import argparse
from pathlib import Path
import sys
from time import sleep

# Make sure the project root is on sys.path whether running from repo root or Safe/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from Safe.hardware.safe_servo import ServoController


class SafeController:
    """Coordinates safe door lock/unlock actions using the calibrated servo."""

    def __init__(self, servo: ServoController) -> None:
        self.servo = servo
        # Track logical state so redundant calls don't needlessly re-sweep the door
        self.is_unlocked: bool = False

    def unlock_door(self, force: bool = False) -> None:
        # Smooth sweep to 800 us prevents snapping the hinge or stressing the linkage
        if not self.is_unlocked or force:
            self.servo.unlock()
            self.is_unlocked = True

    def lock_door(self, force: bool = False) -> None:
        # Smooth sweep to 2100 us seats the door cleanly and releases PWM when settled
        if self.is_unlocked or force:
            self.servo.lock()
            self.is_unlocked = False

    def cycle_test(self, hold_open_s: float = 1.5, hold_closed_s: float = 1.0) -> None:
        # Quick sanity check for door clearance and repeatable lock/unlock travel
        self.unlock_door(force=True)
        sleep(hold_open_s)
        self.lock_door(force=True)
        sleep(hold_closed_s)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Control the 3D-printed safe door lock.")
    parser.add_argument(
        "action",
        nargs="?",
        default="cycle",
        choices=("unlock", "lock", "cycle"),
        help="Safe action to run (default: cycle)",
    )
    parser.add_argument(
        "--hold-open",
        type=float,
        default=1.5,
        help="Seconds to keep the door unlocked during a cycle test",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Keep one ServoController open for the full run so gpiochip15 / GPIO 12 stays clean
    with ServoController() as servo:
        safe = SafeController(servo)

        if args.action == "unlock":
            safe.unlock_door(force=True)
        elif args.action == "lock":
            safe.lock_door(force=True)
        else:
            safe.cycle_test(hold_open_s=args.hold_open)


if __name__ == "__main__":
    main()