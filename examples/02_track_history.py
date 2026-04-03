"""Example: Get track history and compute trip summary."""

import sys
import os
from datetime import datetime, timedelta, timezone

import redis

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.tracksolid_adapter import TracksolidAdapter
from src.track_utils import compute_trip_summary


def main():
    r = redis.Redis(host="localhost", port=6379, db=0)

    adapter = TracksolidAdapter(
        app_key="your_app_key",
        app_secret="your_app_secret",
        user_account="your_account",
        user_password_md5="md5_of_your_password",
        redis_client=r,
    )

    imei = "123456789012345"
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=1)

    # Get track history (max 7 days per query)
    positions = adapter.get_track_history(imei, start, end)

    # Convert to dicts for trip summary
    points = [
        {
            "latitude": p.latitude,
            "longitude": p.longitude,
            "speed": p.speed,
            "gps_time": p.gps_time,
        }
        for p in positions
    ]

    summary = compute_trip_summary(points)
    print(f"Distance: {summary['total_distance_km']} km")
    print(f"Time: {summary['total_time_min']} min")
    print(f"Moving: {summary['moving_time_min']} min")
    print(f"Max speed: {summary['max_speed']} km/h")
    print(f"Stops: {summary['stop_count']}")

    for stop in summary["stops"]:
        print(f"  Stop at ({stop['lat']},{stop['lon']}) for {stop['duration_min']} min")


if __name__ == "__main__":
    main()
