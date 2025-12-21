from configuration import OUTPUT_DIRECTORY
import machine
from helpers import (
    append_line,
    blink_led,
    check_debounce,
    error_blink,
    get_current_location,
    initialize_gps_device,
    list_files,
    read_file_and_print,
    remove_all_files,
)
from server import start_wifi_server, stop_wifi_server, handle_wifi_server

INTERNAL_LED = machine.Pin("LED", machine.Pin.OUT)
BLUE_LED = machine.Pin(6, machine.Pin.OUT)
GREEN_LED = machine.Pin(7, machine.Pin.OUT)
RED_LED = machine.Pin(8, machine.Pin.OUT)
WIFI_BUTTON = machine.Pin(9, machine.Pin.IN, machine.Pin.PULL_UP)
TRACK_BUTTON = machine.Pin(10, machine.Pin.IN, machine.Pin.PULL_UP)

# State variables
wifi_enabled = False
is_wifi_server_running = False
tracking_enabled = False
filename = None

def toggle_wifi(pin):
    global wifi_enabled
    
    # Debouncing
    if not check_debounce('wifi'):
        return
    
    # Check if tracking is running
    if tracking_enabled:
        print("WiFi button inactive: tracking in progress")
        error_blink(RED_LED)
        return
    
    wifi_enabled = not wifi_enabled
    print(f"WiFi enabled: {wifi_enabled}")

def toggle_track(pin):
    global tracking_enabled, filename
    
    # Debouncing
    if not check_debounce('track'):
        return
    
    # Check if wifi is running
    if is_wifi_server_running:
        print("Track button inactive: WiFi server running")
        error_blink(RED_LED)
        return
    
    tracking_enabled = not tracking_enabled
    
    if tracking_enabled:
        print("Tracking started")
    else:
        print("Tracking stopped")
        filename = None  # Reset for next session

WIFI_BUTTON.irq(trigger=machine.Pin.IRQ_FALLING, handler=toggle_wifi)
TRACK_BUTTON.irq(trigger=machine.Pin.IRQ_FALLING, handler=toggle_track)

if __name__ == "__main__":
    # Initialize GPS device at startup
    device, parser = initialize_gps_device()
    print("GPS device initialized")
    
    while True:
        # Handle WiFi mode
        if wifi_enabled:
            if not is_wifi_server_running:
                try:
                    start_wifi_server()
                    is_wifi_server_running = True
                    print("WiFi server started")
                except Exception as e:
                    print(f"WiFi server start error: {e}")
                    error_blink(RED_LED)
                    wifi_enabled = False
            
            # Handle server requests (non-blocking)
            handle_wifi_server(BLUE_LED)
        else:
            if is_wifi_server_running:
                try:
                    stop_wifi_server()
                    is_wifi_server_running = False
                    print("WiFi server stopped")
                except Exception as e:
                    print(f"WiFi server stop error: {e}")
                    error_blink(RED_LED)
        
        # Handle Tracking mode
        if tracking_enabled:
            try:
                status, datetime, location = get_current_location(device, parser)

                if filename is None and status == "OK" and datetime is not None:
                    filename = f"{OUTPUT_DIRECTORY}/{datetime}.txt"
                    print(f"Tracking to file: {filename}")
                
                if location and status == "OK":
                    append_line(filename, location)
                    read_file_and_print(filename)
                    blink_led(GREEN_LED, 1, 0.4)
                elif status == "invalid":
                    error_blink(RED_LED)
            except Exception as e:
                print(f"Tracking error: {e}")
                error_blink(RED_LED)
        
        # RED_LED indicates idle state (neither wifi nor tracking)
        if not wifi_enabled and not tracking_enabled:
            RED_LED.on()
        else:
            RED_LED.off()
        