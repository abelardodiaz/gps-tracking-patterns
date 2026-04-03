"""Example: Get current GPS positions for a fleet."""

import sys
import os

import redis

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.tracksolid_adapter import TracksolidAdapter


def main():
    r = redis.Redis(host="localhost", port=6379, db=0)

    adapter = TracksolidAdapter(
        app_key="your_app_key",
        app_secret="your_app_secret",
        user_account="your_account",
        user_password_md5="md5_of_your_password",
        redis_client=r,
    )

    # Batch fetch positions (max 100 IMEIs per call)
    imeis = ["123456789012345", "123456789012346"]
    positions = adapter.get_positions(imeis)

    for pos in positions:
        print(
            f"{pos.imei}: {pos.latitude},{pos.longitude} "
            f"speed={pos.speed} status={pos.status}"
        )


if __name__ == "__main__":
    main()
