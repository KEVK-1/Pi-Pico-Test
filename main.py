import aioble
import bluetooth
import uasyncio as asyncio
from micropython import const
from machine import ADC, PWM, Pin
import time

'''
# RENAME THIS FILE TO main.py WHEN SAVING TO THE PI PICO (Controller)

# ===============================
# TRANSMITTER CONFIG
# ===============================

_DEVICE_NAME = "engg_200-C1"                               # Your group name, i.e 'B1_A1' for Block 1, Group A1
_GENERIC_SERVICE_UUID = bluetooth.UUID(0x1848)          
_JOYSTICK_CHARACTERISTIC_UUID = bluetooth.UUID(0x2A6E) 
_ADV_INTERVAL_MS = 250_000
_BLE_APPEARANCE_GENERIC_REMOTE_CONTROL = const(384)

# ===============================
# HARDWARE SETUP
# ===============================

# Make sure pin numbers match wiring

adc_top = ADC(27)          # Left joystick vertical
adc_right = ADC(26)         # Right joystick vertical
led = Pin("LED", Pin.OUT)   # LED on Pi Pico

# Set default as disconnected
connected = False
connection = None

# ===============================
# BLE SERVICE
# ===============================

remote_service = aioble.Service(_GENERIC_SERVICE_UUID)
joystick_char = aioble.Characteristic(remote_service,
                                       _JOYSTICK_CHARACTERISTIC_UUID,
                                       read=True,
                                       notify=True)
aioble.register_services(remote_service)

# ===============================
# BLE TASKS
# ===============================

# DO NOT modify either advertise_task() or blink_task() unless absoloutely required.

async def advertise_task():     # Connecting to bluetooth receiver
    global connected, connection
    while True:
        connected = False
        async with await aioble.advertise(_ADV_INTERVAL_MS,
                                          name=_DEVICE_NAME,
                                          appearance=_BLE_APPEARANCE_GENERIC_REMOTE_CONTROL,
                                          services=[_GENERIC_SERVICE_UUID]) as connection:
            connected = True
            await connection.disconnected()

async def joystick_task():      # Sending joystick data to receiver
    global connected
    last_left = last_right = -1
    while True:
        # Read data if connected
        if connected:
            left_val = adc_top.read_u16()
            right_val = adc_right.read_u16()

            # IF ADDING NEW COMPONENTS, READ INPUTS HERE.

            # Send only if changed
            if left_val != last_left or right_val != last_right:
                msg = f"L:{left_val},R:{right_val}"
                joystick_char.notify(connection, msg.encode())
                last_left, last_right = left_val, right_val
                print("Sent →", msg)

        await asyncio.sleep_ms(50)

async def blink_task():     # Pico LED blinks when bluetooth connected
    toggle = True
    while True:
        led.value(toggle)
        toggle = not toggle
        await asyncio.sleep_ms(1000 if connected else 250)


# ===============================
# MAIN LOOP
# ===============================


# MAIN LOOP CODE / CONTROLLER CODE
async def main():
    while True:
        await asyncio.gather(advertise_task(), joystick_task(), blink_task())

asyncio.run(main())




# CODE FOR MOTOR DRIVER
motor_pwm = PWM(Pin(3))  # GP3 -> E2
motor_direction = Pin(4, Pin.OUT)  # GP4 -> M2

# Set a lower PWM frequency
motor_pwm.freq(500)  # 500 Hz

# Test function
def set_motor(speed):
    if speed >= 0:
        motor_direction.value(0)
        speed = int(speed * 65535 / 100)
    else:
        motor_direction.value(1)
        speed = int(-speed * 65535 / 100)
    motor_pwm.duty_u16(speed)

try:
    while True:
        print("Forward 50%")
        set_motor(100)  # Forward half speed
        time.sleep(3)

        print("Forward 100%")
        set_motor(50)  # Forward full speed
        time.sleep(3)

        print("Backward 50%")
        set_motor(-50)  # Reverse half speed
        time.sleep(3)

        print("Stop")
        set_motor(0)
        time.sleep(3)

except KeyboardInterrupt:
    set_motor(0)
    print("Motor stopped")

'''

# RENAME THIS FILE TO main.py WHEN SAVING TO THE PI PICO (Boat)

# ===============================
# RECEIVER CONFIG
# ===============================

_REMOTE_NAME = "engg_200-C1"                               # Your group name, i.e 'B1_A1' for Block 1, Group A1
_GENERIC_SERVICE_UUID = bluetooth.UUID(0x1848)      
_JOYSTICK_CHARACTERISTIC_UUID = bluetooth.UUID(0x2A6E)

connected = False
led = Pin("LED", Pin.OUT)       # LED on Pi Pico
led_green = Pin(2, Pin.OUT)     # Make sure pin number matches wiring

# ===============================
# MOTOR PINS (L298N)
# ===============================



# ===============================
# DEADZONE & MAX SPEED
# ===============================

DEADZONE_LOW = -2
DEADZONE_HIGH = 2
MAX_SPEED = 100

# ===============================
# MOTOR CONTROL
# ===============================

# Motor pins

motor_pwm = PWM(Pin(3))  # GP3 -> E2
motor_pwm.freq(500)  # 500 Hz
motor_direction = Pin(4, Pin.OUT)  # GP4 -> M2

motor_pwm1 = PWM(Pin(16))  # GP3 -> E2
motor_pwm1.freq(500)  # 500 Hz
motor_direction1 = Pin(20, Pin.OUT)  # GP4 -> M2

def set_motor(speed, motor):

    if motor == 'left':

        if speed >= 0:
            motor_direction.value(0)
            speed2 = int(speed * 65535 / 100)
        else:
            motor_direction.value(1)
            speed2 = int(-speed * 65535 / 100)
            if -10 < speed < 10:
                speed2 = 0
        motor_pwm.duty_u16(speed2)
        
    if motor == 'right':
        print(speed)

        if speed >= 0:
            motor_direction1.value(1)
            speed1 = int(speed * 65535 / 100)
        else:
            motor_direction1.value(0)
            speed1 = int(-speed * 65535 / 100)
        if -10 < speed < 10:
            speed1 = 0
        motor_pwm1.duty_u16(speed1)


def stop_motors():  
    motor_pwm.duty_u16(0)


# ===============================
# HANDLE JOYSTICK DATA
# ===============================

def handle_command(cmd: bytes):         # Reading and using joystick data from transmitter
    """
    Expects format: "L:<adc_left>,R:<adc_right>"
    """
    # Decode data from transmitter
    try:
        msg = cmd.decode().strip()
        left_adc = int(msg.split(",")[0].split(":")[1])
        right_adc = int(msg.split(",")[1].split(":")[1])
    except Exception as e:
        print("Parse error:", e)
        stop_motors()
        return

    # Scale ADC 0-65535 → -100..100
    def scale_adc(val):
        speed = int((val / 65535) * 200 - 100)
        #if DEADZONE_LOW <= speed <= DEADZONE_HIGH:
            #return 0
        return speed

    # Get motor speeds


    left_speed = scale_adc(left_adc)
    right_speed = scale_adc(right_adc)


    # Set motor speeds
    set_motor(left_speed, 'left')
    set_motor(right_speed, 'right')


    # Use the line below for debugging
    #print(f"Left={left_speed}, Right={right_speed}")

# ===============================
# BLUETOOTH CONNECT
# ===============================

# DO NOT modify any code in this section, this handles Bluetooth communication.

async def find_remote():        # Finding bluetooth transmitter
    async with aioble.scan(5000, interval_us=30000, window_us=30000, active=True) as scanner:
        async for result in scanner:
            if result.name() == _REMOTE_NAME:
                return result.device
    return None

async def connect_task():       # Connecting to bluetooth transmitter
    global connected
    while True:
        device = await find_remote()
        print("Connecting...")
        if not device:
            await asyncio.sleep(2)
            continue
        try:
            connection = await device.connect()
            print('Connected')
        except asyncio.TimeoutError:
            continue

        async with connection:
            connected = True
            led.on()            # Green LED on (blinking) when connected
            service = await connection.service(_GENERIC_SERVICE_UUID)
            characteristic = await service.characteristic(_JOYSTICK_CHARACTERISTIC_UUID)
            await characteristic.subscribe(notify=True)
            while True:
                try:
                    cmd = await characteristic.notified()
                    handle_command(cmd)
                except Exception as e:
                    print("Error:", e)
                    connected = False
                    led.off()
                    stop_motors()
                    break

        connected = False
        led.off()               # Green LED off when not connected
        stop_motors()           # Make sure motors turn off when connection is lost
        await asyncio.sleep(2)

# ===============================
# LED BLINKER
# ===============================

async def blink_task():             # LEDs blink while bluetooth connected
    toggle = True
    while True:
        led.value(toggle)           # Pico LED
        led_green.value(toggle)     # Green LED
        toggle = not toggle
        await asyncio.sleep_ms(250 if not connected else 1000)

# ===============================
# MAIN LOOP
# ===============================

async def main():
    await asyncio.gather(connect_task(), blink_task())

asyncio.run(main())
