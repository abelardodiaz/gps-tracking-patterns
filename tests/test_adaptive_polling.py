"""Tests for adaptive polling manager."""

from datetime import datetime, timedelta, timezone

from src.adaptive_polling import get_imeis_to_poll


class TestAdaptivePolling:
    def setup_method(self):
        self.now = datetime(2026, 4, 3, 12, 0, 0, tzinfo=timezone.utc)

    def test_moving_always_polled(self):
        devices = [
            {"imei": "001", "status": "moving", "last_gps_time": self.now - timedelta(seconds=10)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == ["001"]

    def test_idle_always_polled(self):
        devices = [
            {"imei": "001", "status": "idle", "last_gps_time": self.now - timedelta(seconds=10)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == ["001"]

    def test_stopped_recent_skipped(self):
        devices = [
            {"imei": "001", "status": "stopped", "last_gps_time": self.now - timedelta(minutes=2)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == []

    def test_stopped_old_polled(self):
        devices = [
            {"imei": "001", "status": "stopped", "last_gps_time": self.now - timedelta(minutes=10)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == ["001"]

    def test_offline_recent_skipped(self):
        devices = [
            {"imei": "001", "status": "offline", "last_gps_time": self.now - timedelta(minutes=5)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == []

    def test_offline_old_polled(self):
        devices = [
            {"imei": "001", "status": "offline", "last_gps_time": self.now - timedelta(minutes=20)},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == ["001"]

    def test_no_gps_time_always_polled(self):
        devices = [
            {"imei": "001", "status": "offline", "last_gps_time": None},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == ["001"]

    def test_polling_disabled_skipped(self):
        devices = [
            {"imei": "001", "status": "moving", "last_gps_time": self.now, "polling_enabled": False},
        ]
        assert get_imeis_to_poll(devices, now=self.now) == []

    def test_mixed_fleet(self):
        devices = [
            {"imei": "001", "status": "moving", "last_gps_time": self.now},
            {"imei": "002", "status": "stopped", "last_gps_time": self.now - timedelta(minutes=2)},
            {"imei": "003", "status": "stopped", "last_gps_time": self.now - timedelta(minutes=10)},
            {"imei": "004", "status": "offline", "last_gps_time": self.now - timedelta(minutes=3)},
            {"imei": "005", "status": "offline", "last_gps_time": self.now - timedelta(minutes=20)},
        ]
        result = get_imeis_to_poll(devices, now=self.now)
        assert result == ["001", "003", "005"]

    def test_naive_datetime_handled(self):
        naive_time = datetime(2026, 4, 3, 11, 50, 0)  # no timezone
        devices = [
            {"imei": "001", "status": "stopped", "last_gps_time": naive_time},
        ]
        result = get_imeis_to_poll(devices, now=self.now)
        assert result == ["001"]  # 10 min old > 5 min threshold
