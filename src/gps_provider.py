"""Abstract GPS provider interface.

Defines the contract that any GPS tracking provider must implement.
Swap providers (Tracksolid, Queclink, Teltonika, etc.) without
changing business logic.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class GPSPosition:
    """Unified GPS position model."""

    imei: str
    latitude: float
    longitude: float
    speed: float
    course: float
    altitude: float
    gps_time: datetime
    server_time: datetime
    status: str  # "moving", "stopped", "idle", "offline"
    acc_on: bool
    satellites: int
    gsm_signal: int
    mileage: float
    raw_data: dict = field(default_factory=dict)


class GPSProvider(ABC):
    """Abstract interface for GPS tracking providers."""

    @abstractmethod
    async def authenticate(self) -> bool: ...

    @abstractmethod
    def get_positions(self, imeis: list[str]) -> list[GPSPosition]: ...

    @abstractmethod
    def get_track_history(
        self, imei: str, start_time: datetime, end_time: datetime
    ) -> list[GPSPosition]: ...

    @abstractmethod
    async def get_mileage(
        self, imei: str, start_time: datetime, end_time: datetime
    ) -> float: ...

    @abstractmethod
    def create_geofence(
        self,
        imei: str,
        name: str,
        points: list[tuple[float, float]],
        fence_type: str = "circle",
    ) -> str: ...

    @abstractmethod
    def delete_geofence(self, imei: str, fence_id: str) -> bool: ...

    @abstractmethod
    def send_command(
        self,
        imei: str,
        instruction_id: int,
        template: str,
        params: Optional[list[str]] = None,
    ) -> dict: ...

    @abstractmethod
    def get_instruction_result(self, imei: str) -> dict: ...

    @abstractmethod
    async def is_healthy(self) -> bool: ...
