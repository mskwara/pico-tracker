import time
import os
from configuration import OUTPUT_DIRECTORY
from helpers import remove_all_files
import network
import socket


# Global variables for WiFi server management
_wifi_ap = None
_server_socket = None
_server_running = False
_last_led_blink = 0


def start_wifi_server():
    """Start WiFi in Access Point mode and run HTTP server for file downloads."""
    global _wifi_ap, _server_socket, _server_running

    # Configure Access Point
    _wifi_ap = network.WLAN(network.AP_IF)
    _wifi_ap.config(essid="ArmiTracker", password="password")
    _wifi_ap.active(True)

    while _wifi_ap.active() == False:
        pass

    print(f"Access Point started: ArmiTracker")
    print(f"IP: {_wifi_ap.ifconfig()[0]}")
    print(f"Netmask: {_wifi_ap.ifconfig()[1]}")
    print(f"Gateway: {_wifi_ap.ifconfig()[2]}")
    print(f"DNS: {_wifi_ap.ifconfig()[3]}")
    print(
        f"Connect your phone to 'ArmiTracker' and open: http://{_wifi_ap.ifconfig()[0]}"
    )

    # Create HTTP server socket
    _server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    _server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    _server_socket.bind(("", 80))
    _server_socket.listen(5)
    _server_socket.setblocking(False)  # Make non-blocking
    _server_running = True

    print("HTTP server started on port 80")
    print(
        "Connect to WiFi 'ArmiTracker' and open browser at http://"
        + _wifi_ap.ifconfig()[0]
    )

    print("Server is non-blocking. Control returns to main loop.")


def handle_wifi_server(blue_led=None):
    """Handle one iteration of WiFi server - must be called repeatedly from main loop."""
    global _server_socket, _server_running, _last_led_blink

    if not _server_running:
        return

    # Blink LED every 2 seconds
    if blue_led:
        current_time = time.time()
        if current_time - _last_led_blink >= 2.0:
            from helpers import blink_led

            blink_led(blue_led, 1, 0.1)
            _last_led_blink = current_time

    # Try to accept client (non-blocking)
    try:
        client, addr = _server_socket.accept()
        print(f"Client connected from {addr}")
        client.settimeout(5.0)  # Set timeout for recv operations

        request = client.recv(1024).decode("utf-8")
        print(f"Request received: {request.split()[0:2] if request else 'empty'}")

        # Parse request
        if request:
            lines = request.split("\r\n")
            if lines:
                request_line = lines[0]
                parts = request_line.split(" ")
                if len(parts) >= 2:
                    method = parts[0]
                    path = parts[1]

                    # Handle different routes
                    if path == "/" or path == "/index.html":
                        # Main page with file list
                        response = _generate_file_list_html()
                        client.send(response.encode("utf-8"))
                    elif path.startswith("/download/"):
                        # Download file
                        filename = path[10:]  # Remove '/download/' prefix
                        _send_file(client, filename)
                    elif path == "/delete_all":
                        # Delete all files
                        count = remove_all_files(OUTPUT_DIRECTORY)
                        response = _generate_delete_response_html(count)
                        client.send(response.encode("utf-8"))
                    else:
                        # 404 Not Found
                        response = "HTTP/1.1 404 Not Found\r\n\r\n404 - Not Found"
                        client.send(response.encode("utf-8"))

        client.close()
        print("Client connection closed")

    except OSError as e:
        # EAGAIN/EWOULDBLOCK means no client waiting (expected for non-blocking socket)
        if e.args[0] not in [11, 35]:  # 11 is EAGAIN, 35 is EWOULDBLOCK
            if _server_running:
                print(f"Server OSError: {e} (errno: {e.args[0]})")
    except Exception as e:
        print(f"Request handling error: {e}")
        import sys
        sys.print_exception(e)
        try:
            client.close()
        except:
            pass


def _generate_file_list_html():
    """Generate HTML page with list of files from /data directory."""
    try:
        files = os.listdir(f"/{OUTPUT_DIRECTORY}")
    except:
        files = []

    html = """HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ArmiTracker - File Manager</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f0f0f0; }
        h1 { color: #333; }
        .container { background: white; padding: 20px; border-radius: 8px; max-width: 600px; margin: 0 auto; }
        .file-list { list-style: none; padding: 0; }
        .file-list li { margin: 10px 0; }
        .file-list a { color: #0066cc; text-decoration: none; font-size: 16px; }
        .file-list a:hover { text-decoration: underline; }
        .delete-btn { 
            background: #dc3545; 
            color: white; 
            border: none; 
            padding: 10px 20px; 
            cursor: pointer; 
            border-radius: 4px; 
            font-size: 16px;
            margin-top: 20px;
        }
        .delete-btn:hover { background: #c82333; }
        .info { color: #666; font-size: 14px; margin-top: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>ArmiTracker File Manager</h1>
        <h2>Available Files</h2>"""

    if files:
        html += '\n        <ul class="file-list">\n'
        for filename in files:
            html += (
                f'            <li><a href="/download/{filename}">{filename}</a></li>\n'
            )
        html += "        </ul>\n"
    else:
        html += "        <p>No files available in /data directory.</p>\n"

    html += (
        """        
        <button class="delete-btn" onclick="if(confirm('Delete ALL files? This cannot be undone!')) window.location.href='/delete_all'">Delete All Files</button>
        
        <div class="info">
            <p>Click on a file name to download it.</p>
            <p>Total files: """
        + str(len(files))
        + """</p>
        </div>
    </div>
</body>
</html>"""
    )

    return html


def _send_file(client, filename):
    """Send file as download response."""
    file_path = f"/{OUTPUT_DIRECTORY}/{filename}"

    try:
        # Check if file exists and get size
        stat = os.stat(file_path)
        file_size = stat[6]

        # Send headers
        client.send(b"HTTP/1.1 200 OK\r\n")
        client.send(b"Content-Type: application/octet-stream\r\n")
        client.send(
            f'Content-Disposition: attachment; filename="{filename}"\r\n'.encode()
        )
        client.send(f"Content-Length: {file_size}\r\n".encode())
        client.send(b"\r\n")

        # Send file content in chunks
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(1024)
                if not chunk:
                    break
                client.send(chunk)

        print(f"File {filename} sent successfully")

    except OSError:
        # File not found
        response = "HTTP/1.1 404 Not Found\r\n\r\n404 - File Not Found"
        client.send(response.encode("utf-8"))
        print(f"File {filename} not found")
    except Exception as e:
        print(f"Error sending file {filename}: {e}")


def _generate_delete_response_html(deleted_count):
    """Generate HTML response after deleting files."""
    html = f"""HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Files Deleted</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f0f0f0; }}
        .container {{ background: white; padding: 20px; border-radius: 8px; max-width: 600px; margin: 0 auto; text-align: center; }}
        h1 {{ color: #28a745; }}
        a {{ color: #0066cc; text-decoration: none; font-size: 16px; }}
        a:hover {{ text-decoration: underline; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Files Deleted</h1>
        <p>Successfully deleted {deleted_count} items.</p>
        <p><a href="/">← Back to file list</a></p>
    </div>
</body>
</html>"""

    return html


def stop_wifi_server():
    """Stop the WiFi server and disable Access Point."""
    global _wifi_ap, _server_socket, _server_running

    print("Stopping WiFi server...")

    # Stop server loop
    _server_running = False

    # Close server socket
    if _server_socket:
        try:
            _server_socket.close()
            print("Server socket closed")
        except Exception as e:
            print(f"Error closing server socket: {e}")
        _server_socket = None

    # Disable Access Point
    if _wifi_ap:
        try:
            _wifi_ap.active(False)
            print("Access Point disabled")
        except Exception as e:
            print(f"Error disabling AP: {e}")
        _wifi_ap = None

    print("WiFi server stopped")
