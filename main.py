# -*- coding:utf-8 -*-

import machine
import time
from helpers import append_line, blink_led, get_current_location, initialize_gps_device, initialize_sd_card, read_file_and_print
from gps_library import L76X, MicropyGPS
from sdcard_library import SDCard

LED = machine.Pin("LED", machine.Pin.OUT)

if __name__ == "__main__":
    blink_led(LED, 3)
    sd = initialize_sd_card()
    if not sd:
        raise SystemExit("Cannot continue without SD card.")

    filename = f"{time.time()}.txt"
    device, parser = initialize_gps_device()

    while True:
        status, location = get_current_location(device, parser)
        if location and status == "OK":
            append_line(filename, location)
            read_file_and_print(filename)
            blink_led(LED)
