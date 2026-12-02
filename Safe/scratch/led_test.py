#import the needed libraries
from gpiozero import LED
from time import sleep
from gpiozero.pins.lgpio import LGPIOFactory

#sets each pin to a specific led
factory = LGPIOFactory(chip=15)
green = LED(24, pin_factory = factory)
red = LED(25, pin_factory = factory)

#turns on the green led for a second then off then the red led for a second then off
green.on()
sleep(1)
green.off()

red.on()
sleep(1)
red.off()