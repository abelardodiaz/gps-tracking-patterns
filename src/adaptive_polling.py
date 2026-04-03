"""Adaptive polling manager for GPS fleet tracking.

Standalone version -- no database dependencies. Accepts a list of device
dicts and returns which IMEIs should be polled based on their current state.

Polling intervals:
- moving/idle: always poll (every cycle, ~30s)
- stopped: skip if last GPS time < 5 min ago
- offline: skip if last GPS time < 15 min ago
"""

import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

STOPPED_SKIP_MINUTES = 5
OFFLINE_SKIP_MINUTES = 15


def get_imeis_to_poll(
    devices: list[dict],
    now: datetime | None = None,
) -> list[str]:
    """Filter which IMEIs should be polled this cycle.

    Each device dict should have:
        imei: str
        status: str ("moving", "stopped", "idle", "offline")
        last_gps_time: datetime | None
        polling_enabled: bool (optional, default True)

    Returns list of IMEIs to poll.
    """
    if now is None:
        now = datetime.now(timezone.utc)

    to_poll = []
    skipped = 0

    for device in devices:
        if not device.get("polling_enabled", True):
            continue

        imei = device.get("imei")
        if not imei:
            continue

        status = (device.get("status") or "").lower()
        last_gps_time = device.get("last_gps_time")

        # Always poll if no GPS time yet (first contact)
        if not last_gps_time:
            to_poll.append(imei)
            continue

        # Ensure timezone-aware
        if isinstance(last_gps_time, datetime) and last_gps_time.tzinfo is None:
            last_gps_time = last_gps_time.replace(tzinfo=timezone.utc)

        age = now - last_gps_time

        # Moving or idle: always poll
        if status in ("moving", "idle", ""):
            to_poll.append(imei)
            continue

        # Stopped: skip if recent
        if status == "stopped":
            if age < timedelta(minutes=STOPPED_SKIP_MINUTES):
                skipped += 1
                continue
            to_poll.append(imei)
            continue

        # Offline: skip if recent
        if status == "offline":
            if age < timedelta(minutes=OFFLINE_SKIP_MINUTES):
                skipped += 1
                continue
            to_poll.append(imei)
            continue

        # Unknown status: poll anyway
        to_poll.append(imei)

    if skipped:
        logger.info("Adaptive polling: %d to poll, %d skipped", len(to_poll), skipped)

    return to_poll
