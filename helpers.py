import time
import machine
from configuration import LOCATION_DATA_INTERVAL, SD_CARD_PINS
from gps_library import L76X, MicropyGPS
from sdcard_library import SDCard

def initialize_gps_device():
    gnss_l76b = L76X(uartx=0, _baudrate=9600)
    gnss_l76b.l76x_exit_backup_mode()
    gnss_l76b.l76x_send_command(gnss_l76b.SET_SYNC_PPS_NMEA_ON)
    parser = MicropyGPS(location_formatting="dd")

    return (gnss_l76b, parser)


last_print_time = 0
def get_current_location(device, parser):
    global last_print_time

    if device.uart_any():
        sentence = parser.update(chr(device.uart_receive_byte()[0])) # type: ignore

        # Display only when we receive a GGA sentence (contains all data: time, position, altitude, satellites)
        # and enough time has passed since the last print
        if sentence and ('GGA' in sentence):
            current_time = time.time()
            if current_time - last_print_time >= LOCATION_DATA_INTERVAL:
                latitude = parser.latitude[0]
                longitude = parser.longitude[0]
                utc_time = parser.timestamp
                altitude = parser.altitude
                satellites = parser.satellites_in_use

                last_print_time = current_time
                location_data = f"{latitude},{longitude};{int(utc_time[0]):02d}:{int(utc_time[1]):02d}:{int(utc_time[2]):02d};{altitude}m;{satellites} satellites"

                return ("OK" if latitude != 0.0 and longitude != 0.0 else "invalid", location_data)
    return (None, None)

def initialize_sd_card():
    """Initialize SPI interface and mount the SD card."""
    try:
        sd = SDCard(
            spi=SD_CARD_PINS["spi_bus"],
            sck=SD_CARD_PINS["sck"],
            mosi=SD_CARD_PINS["mosi"],
            miso=SD_CARD_PINS["miso"],
            cs=SD_CARD_PINS["cs"],
            baudrate=1000000,
            automount=True
        )
        print("SD card mounted successfully.")
        return sd

    except Exception as e:
        print(f"SD card mount failed: {e}")
        print("Check wiring and ensure sdcard.py is present.")
        return None

def append_line(filename, content):
    """Append a new line to a file on the SD card."""
    file_path = f"/sd/{filename}"
    text_to_write = f"{content}\n"

    try:
        with open(file_path, 'a') as file_handle:
            file_handle.write(text_to_write)

        print(f'Line "{content}" appended to {filename}.')

    except Exception as e:
        print(f"File write error: {e}")


def read_file_and_print(filename):
    """Read a file from the SD card and print its contents."""
    file_path = f"/sd/{filename}"

    try:
        with open(file_path, 'r') as file_handle:
            for line in file_handle:
                print(line.rstrip("\n"))
    except Exception as e:
        print(f"File read error: {e}")

def unmount_sd_card(sd):
    try:
        sd.eject()
        print("SD card unmounted successfully.")
    except Exception as e:
        print(f"Unmount error: {e}")

def blink_led(led, times=1, interval=0.2):
    for _ in range(times):
        led.on()
        time.sleep(interval)
        led.off()
        time.sleep(interval)