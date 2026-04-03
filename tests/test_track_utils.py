"""Tests for track computation utilities."""

from datetime import datetime, timezone, timedelta

from src.track_utils import haversine, compute_trip_summary


class TestHaversine:
    def test_same_point(self):
        assert haversine(0, 0, 0, 0) == 0.0

    def test_known_distance(self):
        # Mexico City to Guadalajara ~460 km
        dist = haversine(19.4326, -99.1332, 20.6597, -103.3496)
        assert 450 < dist < 480

    def test_short_distance(self):
        # ~1 km apart
        dist = haversine(19.4326, -99.1332, 19.4416, -99.1332)
        assert 0.9 < dist < 1.1


class TestComputeTripSummary:
    def test_empty_points(self):
        result = compute_trip_summary([])
        assert result["total_distance_km"] == 0
        assert result["stop_count"] == 0

    def test_single_point(self):
        result = compute_trip_summary([{"latitude": 19.4, "longitude": -99.1}])
        assert result["total_distance_km"] == 0

    def test_moving_trip(self):
        t0 = datetime(2026, 4, 3, 10, 0, 0, tzinfo=timezone.utc)
        points = [
            {"latitude": 19.4326, "longitude": -99.1332, "speed": 60, "gps_time": t0},
            {"latitude": 19.4426, "longitude": -99.1332, "speed": 60, "gps_time": t0 + timedelta(minutes=10)},
            {"latitude": 19.4526, "longitude": -99.1332, "speed": 60, "gps_time": t0 + timedelta(minutes=20)},
        ]
        result = compute_trip_summary(points)
        assert result["total_distance_km"] > 0
        assert result["total_time_min"] == 20.0
        assert result["max_speed"] == 60
        assert result["stop_count"] == 0

    def test_detects_stop(self):
        t0 = datetime(2026, 4, 3, 10, 0, 0, tzinfo=timezone.utc)
        points = [
            {"latitude": 19.43, "longitude": -99.13, "speed": 60, "gps_time": t0},
            {"latitude": 19.44, "longitude": -99.13, "speed": 0, "gps_time": t0 + timedelta(minutes=5)},
            {"latitude": 19.44, "longitude": -99.13, "speed": 0, "gps_time": t0 + timedelta(minutes=10)},
            {"latitude": 19.44, "longitude": -99.13, "speed": 0, "gps_time": t0 + timedelta(minutes=15)},
            {"latitude": 19.45, "longitude": -99.13, "speed": 60, "gps_time": t0 + timedelta(minutes=20)},
        ]
        result = compute_trip_summary(points)
        assert result["stop_count"] == 1
        assert result["stops"][0]["duration_min"] == 10.0

    def test_max_speed(self):
        t0 = datetime(2026, 4, 3, 10, 0, 0, tzinfo=timezone.utc)
        points = [
            {"latitude": 19.43, "longitude": -99.13, "speed": 40, "gps_time": t0},
            {"latitude": 19.44, "longitude": -99.13, "speed": 120, "gps_time": t0 + timedelta(minutes=5)},
            {"latitude": 19.45, "longitude": -99.13, "speed": 80, "gps_time": t0 + timedelta(minutes=10)},
        ]
        result = compute_trip_summary(points)
        assert result["max_speed"] == 120
