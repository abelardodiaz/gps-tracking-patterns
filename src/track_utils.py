"""Track computation utilities for GPS route analysis.

Pure math functions -- no external dependencies. Includes:
- Haversine distance calculation
- Trip summary computation (distance, time, stops, speeds)
- Stop detection (consecutive low-speed points > 2 min)
"""

import math
from datetime import datetime


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance in km between two coordinates using Haversine formula."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _parse_time(t) -> datetime | None:
    if t is None:
        return None
    if isinstance(t, datetime):
        return t
    try:
        return datetime.fromisoformat(str(t))
    except (ValueError, TypeError):
        return None


def compute_trip_summary(points: list[dict]) -> dict:
    """Compute trip summary from a list of track points.

    Each point must have: latitude, longitude, speed, gps_time.
    A stop = consecutive sequence with speed < 3 km/h and duration > 2 min.

    Returns dict with: total_distance_km, total_time_min, moving_time_min,
    stopped_time_min, max_speed, avg_speed, stop_count, stops.
    """
    empty = {
        "total_distance_km": 0,
        "total_time_min": 0,
        "moving_time_min": 0,
        "stopped_time_min": 0,
        "max_speed": 0,
        "avg_speed": 0,
        "stop_count": 0,
        "stops": [],
    }

    if not points or len(points) < 2:
        return empty

    valid = [p for p in points if p.get("latitude") and p.get("longitude")]
    if len(valid) < 2:
        return empty

    total_distance = 0.0
    for i in range(1, len(valid)):
        total_distance += haversine(
            valid[i - 1]["latitude"],
            valid[i - 1]["longitude"],
            valid[i]["latitude"],
            valid[i]["longitude"],
        )

    first_time = _parse_time(valid[0].get("gps_time"))
    last_time = _parse_time(valid[-1].get("gps_time"))
    total_time_min = 0.0
    if first_time and last_time:
        total_time_min = (last_time - first_time).total_seconds() / 60.0

    moving_seconds = 0.0
    stopped_seconds = 0.0
    speeds_moving = []
    max_speed = 0.0

    for i in range(1, len(valid)):
        t_prev = _parse_time(valid[i - 1].get("gps_time"))
        t_curr = _parse_time(valid[i].get("gps_time"))
        speed = valid[i].get("speed", 0) or 0

        if speed > max_speed:
            max_speed = speed

        if t_prev and t_curr:
            dt = (t_curr - t_prev).total_seconds()
            if dt < 0:
                dt = 0
            if speed >= 3:
                moving_seconds += dt
                speeds_moving.append(speed)
            else:
                stopped_seconds += dt

    avg_speed = sum(speeds_moving) / len(speeds_moving) if speeds_moving else 0

    stops = []
    stop_start_idx = None

    for i, p in enumerate(valid):
        speed = p.get("speed", 0) or 0
        if speed < 3:
            if stop_start_idx is None:
                stop_start_idx = i
        else:
            if stop_start_idx is not None:
                _add_stop_if_valid(valid, stop_start_idx, i - 1, stops)
                stop_start_idx = None

    if stop_start_idx is not None:
        _add_stop_if_valid(valid, stop_start_idx, len(valid) - 1, stops)

    return {
        "total_distance_km": round(total_distance, 2),
        "total_time_min": round(total_time_min, 1),
        "moving_time_min": round(moving_seconds / 60, 1),
        "stopped_time_min": round(stopped_seconds / 60, 1),
        "max_speed": round(max_speed, 1),
        "avg_speed": round(avg_speed, 1),
        "stop_count": len(stops),
        "stops": stops,
    }


def _add_stop_if_valid(
    valid: list[dict], start_idx: int, end_idx: int, stops: list[dict]
) -> None:
    """Add stop to list if duration > 2 min."""
    t_start = _parse_time(valid[start_idx].get("gps_time"))
    t_end = _parse_time(valid[end_idx].get("gps_time"))
    if t_start and t_end:
        duration_min = (t_end - t_start).total_seconds() / 60.0
        if duration_min > 2:
            stops.append({
                "lat": valid[start_idx]["latitude"],
                "lon": valid[start_idx]["longitude"],
                "start_time": str(t_start),
                "end_time": str(t_end),
                "duration_min": round(duration_min, 1),
            })
