"""Example: Adaptive polling -- decide which devices to poll."""

import sys
import os
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.adaptive_polling import get_imeis_to_poll


def main():
    now = datetime.now(timezone.utc)

    # Simulated fleet state
    devices = [
        {
            "imei": "001",
            "status": "moving",
            "last_gps_time": now - timedelta(seconds=30),
        },
        {
            "imei": "002",
            "status": "stopped",
            "last_gps_time": now - timedelta(minutes=2),  # recent, will skip
        },
        {
            "imei": "003",
            "status": "stopped",
            "last_gps_time": now - timedelta(minutes=10),  # old, will poll
        },
        {
            "imei": "004",
            "status": "offline",
            "last_gps_time": now - timedelta(minutes=3),  # recent, will skip
        },
        {
            "imei": "005",
            "status": "offline",
            "last_gps_time": now - timedelta(minutes=20),  # old, will poll
        },
        {
            "imei": "006",
            "status": "idle",
            "last_gps_time": now - timedelta(minutes=1),
        },
    ]

    to_poll = get_imeis_to_poll(devices, now=now)
    print(f"Devices to poll: {to_poll}")
    # Expected: ["001", "003", "005", "006"]
    # Skipped: "002" (stopped < 5 min), "004" (offline < 15 min)


if __name__ == "__main__":
    main()
