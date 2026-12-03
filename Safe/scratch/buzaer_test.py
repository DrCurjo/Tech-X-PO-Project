from time import sleep
from gpiozero import Buzzer
from gpiozero.pins.lgpio import LGPIOFactory

factory = LGPIOFactory(chip=15)
buzzer = Buzzer(18, pin_factory=factory)

try:
    buzzer.on()
    sleep(0.5)
    buzzer.off()
    sleep(0.3)
    buzzer.on()
    sleep(0.2)
    buzzer.off()
finally:
    buzzer.close()