# Imports the needed libraries
from time import sleep
import lgpio

# Sets the default chip and pins for the red and green LEDs
DEFAULT_CHIP = 15
DEFAULT_RED_PIN = 17
DEFAULT_GREEN_PIN = 27


# Class to control the safe's red and green status LEDs
class LEDController:
    def __init__(
        self,
        red_pin: int = DEFAULT_RED_PIN,
        green_pin: int = DEFAULT_GREEN_PIN,
        chip: int = DEFAULT_CHIP,
    ) -> None:
        self.red_pin = red_pin
        self.green_pin = green_pin
        self.chip = chip
        self._handle = lgpio.gpiochip_open(self.chip)
        if self._handle < 0:
            raise RuntimeError(
                f"Failed to open gpiochip{self.chip}: {lgpio.error_text(self._handle)}"
            )

        for pin in (self.red_pin, self.green_pin):
            rc = lgpio.gpio_claim_output(self._handle, pin)
            if rc < 0:
                self.close()
                raise RuntimeError(
                    f"Failed to claim GPIO {pin}: {lgpio.error_text(rc)}"
                )

        self.set_locked()

    #Method to write the state of a specified pin (1 for on, 0 for off)
    def _write_pin(self, pin: int, state: int) -> None:
        lgpio.gpio_write(self._handle, pin, 1 if state else 0)

    #Method that flashes a specified pin a certain number of times with specified on and off durations
    def _flash_pin(
        self, pin: int, flashes: int = 3, on_s: float = 0.12, off_s: float = 0.12
    ) -> None:
        for _ in range(flashes):
            self._write_pin(pin, 1)
            sleep(on_s)
            self._write_pin(pin, 0)
            sleep(off_s)

    #Method for the default position of the safe: red LED on, green LED off
    def set_locked(self) -> None:
        self._write_pin(self.green_pin, 0)
        self._write_pin(self.red_pin, 1)

    #Method to show an error state: red LED flashes, then returns to solid red
    def flash_error(self, flashes: int = 4, on_s: float = 0.12, off_s: float = 0.10) -> None:
        self._write_pin(self.green_pin, 0)
        self._flash_pin(self.red_pin, flashes=flashes, on_s=on_s, off_s=off_s)
        self.set_locked()

    #Method to show a successful unlock: red LED off, green LED flashes, then stays solid green
    def unlock_sequence(self, flashes: int = 3, on_s: float = 0.12, off_s: float = 0.10) -> None:
        self._write_pin(self.red_pin, 0)
        self._flash_pin(self.green_pin, flashes=flashes, on_s=on_s, off_s=off_s)
        self._write_pin(self.green_pin, 1)

    #Method to return to the default locked state: red LED on, green LED off
    def close_safe(self) -> None:
        self.set_locked()

    #Method to turn off both LEDs
    def all_off(self) -> None:
        self._write_pin(self.red_pin, 0)
        self._write_pin(self.green_pin, 0)

    #Method to release the GPIO lines and close the lgpio chip handle
    def close(self) -> None:
        if getattr(self, "_handle", None) is not None and self._handle >= 0:
            try:
                self.all_off()
                for pin in (self.red_pin, self.green_pin):
                    lgpio.gpio_free(self._handle, pin)
            finally:
                lgpio.gpiochip_close(self._handle)
                self._handle = -1

    #Context manager methods to allow using the LEDController in a 'with' statement
    def __enter__(self) -> "LEDController":
        return self

    #Context manager exit method to ensure resources are cleaned up when exiting the 'with' block
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

# Test code to see if LEDController class works correctly
if __name__ == "__main__":
    with LEDController() as leds:
        sleep(0.5)            # Default solid red
        leds.flash_error()    # Flash red on failed unlock
        sleep(0.4)
        leds.unlock_sequence() # Flash green, then stay solid green
        sleep(1.0)
        leds.close_safe()     # Back to solid red when closed