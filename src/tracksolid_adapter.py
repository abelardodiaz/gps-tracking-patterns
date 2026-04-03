"""Tracksolid / JimiIoT GPS provider adapter.

Production adapter implementing GPSProvider interface for the Tracksolid
Open API. Includes circuit breaker, retry with exponential backoff,
metrics collection, and batch position fetching.

Usage:
    adapter = TracksolidAdapter(
        app_key="your_app_key",
        app_secret="your_app_secret",
        user_account="your_account",
        user_password_md5="md5_of_password",
        redis_client=redis_conn,
    )
    positions = adapter.get_positions(["imei1", "imei2"])
"""

import hashlib
import json as _json
import logging
import time
from datetime import datetime, timezone
from typing import Optional

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from .circuit_breaker import RedisCircuitBreaker
from .exceptions import ProviderAPIError, RateLimitExceededError
from .gps_provider import GPSPosition, GPSProvider
from .tracksolid_auth import TracksolidAuth

logger = logging.getLogger(__name__)


class TracksolidAdapter(GPSProvider):
    """Adapter for Tracksolid / JimiIoT Open API."""

    def __init__(
        self,
        app_key: str,
        app_secret: str,
        user_account: str,
        user_password_md5: str,
        redis_client,
        base_url: str = "https://us-open.tracksolidpro.com/route/rest",
        cb_failure_threshold: int = 5,
        cb_recovery_timeout: int = 60,
    ):
        self.app_key = app_key
        self.app_secret = app_secret
        self.base_url = base_url
        self.auth = TracksolidAuth(
            app_key=app_key,
            app_secret=app_secret,
            user_account=user_account,
            user_password_md5=user_password_md5,
            redis_client=redis_client,
            base_url=base_url,
        )
        self.redis = redis_client
        self.http = httpx.Client(timeout=30.0)
        self.circuit_breaker = RedisCircuitBreaker(
            redis_client,
            failure_threshold=cb_failure_threshold,
            recovery_timeout=cb_recovery_timeout,
            key_prefix="gps:cb",
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=2, max=30, jitter=2),
        retry=retry_if_exception_type(
            (httpx.TimeoutException, httpx.HTTPStatusError, RateLimitExceededError)
        ),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _api_call(self, params: dict) -> dict:
        """Execute API call with retry, backoff, circuit breaker, and metrics."""
        self.circuit_breaker.before_call()
        t0 = time.monotonic()
        try:
            response = self.http.post(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()

            if data.get("code") == 1006:
                raise RateLimitExceededError(
                    f"Rate limit: {data.get('message', 'too many requests')}"
                )

            self.circuit_breaker.on_success()
            return data
        except (
            httpx.TimeoutException,
            httpx.HTTPStatusError,
            RateLimitExceededError,
        ):
            self.circuit_breaker.on_failure()
            self._record_error()
            raise
        finally:
            latency_ms = (time.monotonic() - t0) * 1000
            self._record_latency(latency_ms)

    def _record_latency(self, latency_ms: float):
        try:
            self.redis.lpush("gps:metrics:latency", f"{latency_ms:.1f}")
            self.redis.ltrim("gps:metrics:latency", 0, 999)
        except Exception:
            pass

    def _record_error(self):
        try:
            self.redis.incr("gps:stats:api_errors")
        except Exception:
            pass

    async def authenticate(self) -> bool:
        return self.auth.ensure_valid_token()

    def get_positions(self, imeis: list[str]) -> list[GPSPosition]:
        """Get current positions for a list of IMEIs (batched, max 100 per call)."""
        self.auth.ensure_valid_token()
        positions = []

        for i in range(0, len(imeis), 100):
            batch = imeis[i : i + 100]
            params = self._build_params(
                method="jimi.device.location.get",
                imeis=",".join(batch),
                map_type="GOOGLE",
            )
            data = self._api_call(params)

            if data.get("code") == 0:
                for item in data.get("result", []):
                    pos = self._to_gps_position(item)
                    if pos:
                        positions.append(pos)
            else:
                raise ProviderAPIError(
                    f"API error: {data.get('message')}",
                    code=data.get("code"),
                    response=data,
                )

        return positions

    def get_track_history(
        self, imei: str, start_time: datetime, end_time: datetime
    ) -> list[GPSPosition]:
        """Get track history for a device (max 7 days per query)."""
        if (end_time - start_time).days > 7:
            raise ValueError("Max range is 7 days per query")

        self.auth.ensure_valid_token()
        params = self._build_params(
            method="jimi.device.track.list",
            imei=imei,
            begin_time=start_time.strftime("%Y-%m-%d %H:%M:%S"),
            end_time=end_time.strftime("%Y-%m-%d %H:%M:%S"),
            map_type="GOOGLE",
        )
        data = self._api_call(params)

        positions = []
        if data.get("code") == 0:
            for item in data.get("result", []):
                if not item.get("imei"):
                    item["imei"] = imei
                pos = self._to_gps_position(item)
                if pos:
                    positions.append(pos)
        return positions

    async def get_mileage(
        self, imei: str, start_time: datetime, end_time: datetime
    ) -> float:
        """Get accumulated mileage for a device in a time range."""
        self.auth.ensure_valid_token()
        params = self._build_params(
            method="jimi.device.track.mileage",
            imei=imei,
            begin_time=start_time.strftime("%Y-%m-%d %H:%M:%S"),
            end_time=end_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        data = self._api_call(params)
        return float(data.get("result", {}).get("mileage", 0.0))

    def create_geofence(
        self,
        imei: str,
        name: str,
        points: list[tuple[float, float]],
        fence_type: str = "circle",
    ) -> str:
        """Create a geofence on the Tracksolid platform."""
        self.auth.ensure_valid_token()
        if fence_type == "circle":
            lat, lng = points[0]
            radius = points[1][0] if len(points) > 1 else 500
            fence_points = f"{lat},{lng},{radius}"
        else:
            fence_points = ";".join(f"{lat},{lng}" for lat, lng in points)

        params = self._build_params(
            method="jimi.open.device.fence.create",
            imei=imei,
            fence_name=name,
            fence_type=fence_type,
            points=fence_points,
        )
        data = self._api_call(params)
        return str(data.get("result", {}).get("fenceId", ""))

    def delete_geofence(self, imei: str, fence_id: str) -> bool:
        """Delete a geofence from the Tracksolid platform."""
        self.auth.ensure_valid_token()
        params = self._build_params(
            method="jimi.open.device.fence.delete",
            imei=imei,
            fence_id=fence_id,
        )
        data = self._api_call(params)
        return data.get("code") == 0

    def send_command(
        self,
        imei: str,
        instruction_id: int,
        template: str,
        params: Optional[list[str]] = None,
    ) -> dict:
        """Send a remote command to a device."""
        self.auth.ensure_valid_token()
        inst_param = {
            "inst_id": str(instruction_id),
            "inst_template": template,
            "params": params or [],
            "is_cover": "true",
        }

        api_params = self._build_params(
            method="jimi.open.instruction.send",
            imei=imei,
            inst_param_json=_json.dumps(inst_param),
        )
        data = self._api_call(api_params)

        if data.get("code") != 0:
            raise ProviderAPIError(
                f"Command error: {data.get('message', 'unknown')}",
                code=data.get("code"),
                response=data,
            )
        return data

    def get_instruction_result(self, imei: str) -> dict:
        """Poll the result of the last command sent to a device."""
        self.auth.ensure_valid_token()
        params = self._build_params(
            method="jimi.open.instruction.result",
            imei=imei,
        )
        return self._api_call(params)

    def get_alarm_list(
        self, imei: str, begin_time: str, end_time: str
    ) -> list[dict]:
        """Get alarm list for a device in a time range.

        Alarm types: 6=speed(terminal), 41=acceleration, 48=braking,
        ACC_ON/ACC_OFF=ignition, in/out=geofence.
        """
        self.auth.ensure_valid_token()
        params = self._build_params(
            method="jimi.device.alarm.list",
            imei=imei,
            begin_time=begin_time,
            end_time=end_time,
        )
        data = self._api_call(params)
        if data.get("code") == 0:
            return data.get("result", [])
        return []

    async def is_healthy(self) -> bool:
        try:
            return self.auth.ensure_valid_token()
        except Exception:
            return False

    def _build_params(self, method: str, **kwargs) -> dict:
        """Build signed API params with MD5 signature."""
        token = self.auth.get_token()
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        params = {
            "method": method,
            "app_key": self.app_key,
            "timestamp": timestamp,
            "access_token": token or "",
            "v": "0.9",
            "format": "json",
            "sign_method": "md5",
        }
        params.update(kwargs)

        sign_string = self.app_secret
        for key in sorted(params.keys()):
            sign_string += f"{key}{params[key]}"
        sign_string += self.app_secret
        params["sign"] = hashlib.md5(sign_string.encode()).hexdigest().upper()

        return params

    def _to_gps_position(self, raw: dict) -> Optional[GPSPosition]:
        """Convert raw Tracksolid response to GPSPosition."""
        try:
            lat = float(raw.get("lat", 0))
            lng = float(raw.get("lng", 0))
            if lat == 0.0 and lng == 0.0:
                return None

            speed = float(raw.get("speed") or raw.get("gpsSpeed") or 0)
            acc = bool(raw.get("acc", 0))

            if speed > 3:
                status = "moving"
            elif acc:
                status = "idle"
            elif raw.get("positionType") == "offline":
                status = "offline"
            else:
                status = "stopped"

            gps_time = self._parse_ts(raw.get("gpsTime"))
            server_time = self._parse_ts(raw.get("serverTime"))

            return GPSPosition(
                imei=str(raw.get("imei") or ""),
                latitude=lat,
                longitude=lng,
                speed=speed,
                course=float(raw.get("course") or raw.get("direction") or 0),
                altitude=float(raw.get("altitude", 0)),
                gps_time=gps_time,
                server_time=server_time,
                status=status,
                acc_on=acc,
                satellites=int(raw.get("satellite", 0)),
                gsm_signal=int(raw.get("gsm", 0)),
                mileage=float(raw.get("mileage", 0)),
                raw_data=raw,
            )
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_ts(ts_str: Optional[str]) -> datetime:
        if not ts_str:
            return datetime.now(timezone.utc)
        try:
            return datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return datetime.now(timezone.utc)
