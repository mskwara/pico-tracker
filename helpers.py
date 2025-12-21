import time
import os
import math
from configuration import LOCATION_DATA_INTERVAL
from gps_library import L76X, MicropyGPS


def initialize_gps_device():
    gnss_l76b = L76X(uartx=0, _baudrate=9600)
    gnss_l76b.l76x_exit_backup_mode()
    gnss_l76b.l76x_send_command(gnss_l76b.SET_SYNC_PPS_NMEA_ON)
    parser = MicropyGPS(location_formatting="dd", local_offset=1)

    return (gnss_l76b, parser)


last_print_time = 0
last_latitude = None
last_longitude = None


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates in meters using Haversine formula."""
    R = 6371000  # Earth radius in meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def get_current_location(device, parser):
    global last_print_time, last_latitude, last_longitude

    if device.uart_any():
        sentence = parser.update(chr(device.uart_receive_byte()[0]))  # type: ignore

        current_time = time.time()
        if current_time - last_print_time >= LOCATION_DATA_INTERVAL:
            # Display only when we receive a GGA sentence (contains all data: time, position, altitude, satellites)
            # and enough time has passed since the last print
            if sentence and ("GGA" in sentence):
                latitude = parser.latitude[0]
                longitude = parser.longitude[0]
                utc_time = parser.timestamp
                utc_date = parser.date
                altitude = parser.altitude
                satellites = parser.satellites_in_use

                status = "OK" if latitude != 0.0 and longitude != 0.0 else "invalid"

                # Calculate speed based on previous position
                speed = 0.0
                if (
                    last_latitude is not None
                    and last_longitude is not None
                    and last_print_time > 0
                ):
                    distance = calculate_distance(
                        last_latitude, last_longitude, latitude, longitude
                    )
                    time_diff = current_time - last_print_time
                    if time_diff > 0:
                        speed = distance / time_diff  # Speed in m/s

                if status == "OK":
                    # Update last known position and time
                    last_latitude = latitude
                    last_longitude = longitude
                    last_print_time = current_time

                datetime = f"{utc_date[0]:02d}-{utc_date[1]:02d}-{utc_date[2]:02d}-{int(utc_time[0]):02d}-{int(utc_time[1]):02d}"
                location_data = f"{latitude},{longitude};{int(utc_time[0]):02d}:{int(utc_time[1]):02d}:{int(utc_time[2]):02d};{altitude}m;{satellites} satellites;{speed:.2f}m/s"

                return (status, datetime, location_data)
            else:
                last_print_time = current_time
                return ("invalid", None, None)
    return (None, None, None)


def append_line(filename, content):
    """Append a new line to a file in Pico internal storage."""
    file_path = f"/{filename}"
    text_to_write = f"{content}\n"

    try:
        # Create all necessary parent directories (supports nested folders like data/sub/123.txt)
        parts = file_path.strip("/").split("/")
        if len(parts) >= 2:
            current_path = ""
            for folder in parts[:-1]:  # All parts except the filename
                current_path += "/" + folder
                try:
                    os.stat(current_path)
                except OSError:
                    os.mkdir(
                        current_path
                    )  # Create if doesn't exist; ignore if already exists

        with open(file_path, "a") as file_handle:
            file_handle.write(text_to_write)

        print(f'Line "{content}" appended to {filename}.')

    except Exception as e:
        print(f"File write error: {e}")


def read_file_and_print(filename):
    """Read a file from the SD card and print its contents."""
    file_path = f"/{filename}"

    try:
        with open(file_path, "r") as file_handle:
            for line in file_handle:
                print(line.rstrip("\n"))
    except Exception as e:
        print(f"File read error: {e}")


def list_files(directory):
    """List all files in a directory."""
    dir_path = f"/{directory}"

    try:
        files = os.listdir(dir_path)
        print(f"Files in {directory}:")
        for file in files:
            print(f"  - {file}")
        return files
    except Exception as e:
        print(f"Directory listing error: {e}")
        return []


def remove_all_files(directory):
    """Remove all files and subdirectories in a directory."""
    dir_path = f"/{directory}"

    def remove_recursive(path):
        """Recursively remove files and directories."""
        removed_files = 0
        removed_dirs = 0

        try:
            items = os.listdir(path)
            for item in items:
                item_path = f"{path}/{item}"
                try:
                    stat = os.stat(item_path)
                    # Check if it's a directory (S_IFDIR flag: 0x4000)
                    if stat[0] & 0x4000:
                        # Recursively remove directory contents
                        sub_files, sub_dirs = remove_recursive(item_path)
                        removed_files += sub_files
                        removed_dirs += sub_dirs
                        # Remove the now-empty directory
                        os.rmdir(item_path)
                        print(f"Removed directory: {item}")
                        removed_dirs += 1
                    else:
                        # Remove file
                        os.remove(item_path)
                        print(f"Removed file: {item}")
                        removed_files += 1
                except Exception as e:
                    print(f"Failed to remove {item}: {e}")
        except Exception as e:
            print(f"Error accessing {path}: {e}")

        return removed_files, removed_dirs

    try:
        files_count, dirs_count = remove_recursive(dir_path)
        print(f"Total removed: {files_count} files, {dirs_count} directories")
        return files_count + dirs_count
    except Exception as e:
        print(f"Directory access error: {e}")
        return 0


def blink_led(led, times=1, interval=0.2):
    for _ in range(times):
        led.on()
        time.sleep(interval)
        led.off()
        time.sleep(interval)


def error_blink(led):
    """Blink LED twice to indicate error or inactive button press."""
    blink_led(led, 2, 0.1)


# Debouncing state
_last_button_times = {}


def check_debounce(button_id, debounce_time=0.3):
    """Check if enough time has passed since last button press.

    Args:
        button_id: Unique identifier for the button (e.g., 'wifi' or 'track')
        debounce_time: Minimum time between button presses in seconds

    Returns:
        True if button press should be processed, False if debouncing
    """
    current_time = time.time()
    last_time = _last_button_times.get(button_id, 0)

    if current_time - last_time < debounce_time:
        return False

    _last_button_times[button_id] = current_time
    return True
