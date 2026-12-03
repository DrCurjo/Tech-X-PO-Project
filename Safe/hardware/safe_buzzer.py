# Imports the needed libraries
from time import sleep
import lgpio

# Sets the default chip and pin for the buzzer
DEFAULT_CHIP = 15
DEFAULT_PIN = 18


# Class to make controlling the buzzer easier
class BuzzerController:
    # Initializes the buzzer controller with the specified pin and chip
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

    # Method to play a tone on the buzzer with the specified frequency, duration, duty cycle, and optional pause after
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

    # Method that plays a happy sound for when the safe is unlocked
    def happy_sound(self) -> None:
        self.tone(784, 0.09, pause_after_s=0.03)   # G5
        self.tone(988, 0.09, pause_after_s=0.03)   # B5
        self.tone(1319, 0.18, pause_after_s=0.0)   # E6

    # Method that plays a mad sound for when the safe remains locked
    def mad_sound(self) -> None:
        self.tone(240, 0.22, duty_cycle=60.0, pause_after_s=0.08)
        self.tone(180, 0.30, duty_cycle=60.0, pause_after_s=0.0)

    # Releases the GPIO line and closes the lgpio chip handle
    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                lgpio.tx_pwm(self._handle, self.pin, 1000, 0)
                lgpio.gpio_write(self._handle, self.pin, 0)
                lgpio.gpio_free(self._handle, self.pin)
            finally:
                lgpio.gpiochip_close(self._handle)
                self._handle = -1

    #Context manager methods to allow using the BuzzerController in a 'with' statement
    def __enter__(self) -> "BuzzerController":
        return self

    #Context manager exit method to ensure resources are cleaned up when exiting the 'with' block
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

# Test code to see if BuzzerController class works correctly
if __name__ == "__main__":
    with BuzzerController() as buzzer:
        buzzer.happy_sound()
        sleep(0.25)
        buzzer.mad_sound()