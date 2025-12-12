from configuration import OUTPUT_DIRECTORY
import machine
from helpers import (
    append_line,
    blink_led,
    get_current_location,
    initialize_gps_device,
    list_files,
    read_file_and_print,
    remove_all_files,
)

LED = machine.Pin("LED", machine.Pin.OUT)

if __name__ == "__main__":
    blink_led(LED, 3)

    filename = None
    device, parser = initialize_gps_device()

    while True:
        status, datetime, location = get_current_location(device, parser)

        if filename is None and status == "OK" and datetime is not None:
            filename = f"{OUTPUT_DIRECTORY}/{datetime}.txt"
        if location and status == "OK":
            append_line(filename, location)
            read_file_and_print(filename)
            blink_led(LED, 1, 0.4)
        elif status == "invalid":
            blink_led(LED, 2, 0.1)
