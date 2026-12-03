
#!/usr/bin/env python3

import subprocess
import sys

# Hotspot configuration
INTERFACE = "wlan0"
CONNECTION_NAME = "robot-hotspot"
SSID = "Robot-Control"
PASSWORD = "pieeye**"


def start_hotspot():
    print(f"Starting Wi-Fi hotspot: {SSID}")

    command = [
        "nmcli",
        "device",
        "wifi",
        "hotspot",
        "ifname", INTERFACE,
        "con-name", CONNECTION_NAME,
        "ssid", SSID,
        "password", PASSWORD
    ]

    try:
        subprocess.run(
            command,
            check=True,
            text=True
        )

        print(f"\nHotspot '{SSID}' started successfully!")

    except subprocess.CalledProcessError as e:
        print(f"\nFailed to start hotspot: {e}")
        sys.exit(1)

    except FileNotFoundError:
        print("Error: nmcli is not installed.")
        sys.exit(1)

def stop_hotspot():
    print(f"Stopping Wi-Fi hotspot: {SSID}")

    try:
        result = subprocess.run(
            ["nmcli", "device", "disconnect", f"{INTERFACE}"],
            capture_output=True,
            text=True,
            check=True
        )

        print("Hotspot stopped successfully.")
        return True

    except subprocess.CalledProcessError as e:
        print(f"Failed to stop hotspot: {e.stderr}")
        return False

    except FileNotFoundError:
        print("NetworkManager (nmcli) is not installed.")
        return False

if __name__ == "__main__":
    start_hotspot()
