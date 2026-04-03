# GPS Tracking Patterns

6 patterns de produccion para integracion con GPS fleet tracking via Tracksolid/JimiIoT Open API.

## El Problema

Las plataformas GPS fleet (Tracksolid, Queclink, Teltonika) tienen APIs con documentacion fragmentaria, autenticacion MD5 no estandar, rate limits no documentados, y se caen bajo carga sin retornar errores claros. No hay SDKs oficiales en Python.

## Los Patterns

| # | Pattern | Descripcion | Archivo |
|---|---------|-------------|---------|
| 01 | GPS Provider Interface | Contrato abstracto para cualquier proveedor GPS (swap sin cambiar logica) | `src/gps_provider.py` |
| 02 | Tracksolid Adapter | Implementacion completa: auth, positions, tracks, geofences, commands, alarms | `src/tracksolid_adapter.py` |
| 03 | OAuth + MD5 Signing | Token caching en Redis con TTL y firma MD5 (mecanismo custom de Tracksolid) | `src/tracksolid_auth.py` |
| 04 | Redis Circuit Breaker | Circuit breaker con estado persistido en Redis, configurable por servicio | `src/circuit_breaker.py` |
| 05 | Track Utils | Haversine, trip summary, stop detection -- puro math, sin dependencias | `src/track_utils.py` |
| 06 | Adaptive Polling | Decide que dispositivos pollear segun estado (moving/stopped/offline) | `src/adaptive_polling.py` |

## Uso Rapido

```bash
pip install httpx redis tenacity
```

```python
import redis
from src.tracksolid_adapter import TracksolidAdapter

r = redis.Redis()
adapter = TracksolidAdapter(
    app_key="your_key",
    app_secret="your_secret",
    user_account="your_account",
    user_password_md5="md5_of_password",
    redis_client=r,
)

positions = adapter.get_positions(["imei1", "imei2"])
for pos in positions:
    print(f"{pos.imei}: {pos.latitude},{pos.longitude} [{pos.status}]")
```

## Estructura

```
gps-tracking-patterns/
  src/
    gps_provider.py         # Abstract GPS provider interface
    tracksolid_adapter.py   # Tracksolid/JimiIoT adapter
    tracksolid_auth.py      # OAuth + MD5 token manager
    circuit_breaker.py      # Redis-backed circuit breaker
    track_utils.py          # Haversine, trip summary, stop detection
    adaptive_polling.py     # State-based polling interval manager
    exceptions.py           # Custom exceptions
  examples/
    01_get_positions.py
    02_track_history.py
    03_adaptive_polling.py
    04_circuit_breaker.py
  tests/
    test_track_utils.py     # Haversine + trip summary tests
    test_adaptive_polling.py # Polling logic tests
    test_circuit_breaker.py # Circuit breaker tests (FakeRedis)
  docs/
    TRACKSOLID-PROTOCOL.md  # Referencia del protocolo Tracksolid
```

## Stack

- **Python 3.10+**
- **httpx** -- HTTP client para API calls
- **redis** -- Cache de tokens, estado del circuit breaker, metricas
- **tenacity** -- Retry con exponential backoff y jitter

## Protocolo Tracksolid

Ver [docs/TRACKSOLID-PROTOCOL.md](docs/TRACKSOLID-PROTOCOL.md) para referencia completa: autenticacion MD5, endpoints, rate limits, formatos de respuesta y alarm types.

## Tests

```bash
pip install pytest
pytest tests/ -v
```

25 tests sin dependencias externas (FakeRedis para circuit breaker, pure math para track utils).

## Contexto

Extraidos de un sistema de fleet monitoring en produccion con 26 endpoints FastAPI, 6 modelos PostgreSQL y adaptive polling via Celery. El circuit breaker y retry fueron criticos: Tracksolid rate-limita con codigo 1006 sin documentar el threshold, y los timeouts bajo carga no retornan HTTP error.

Lecciones aprendidas:
- Token OAuth nunca debe pedirse mas de 1x por 30s (rate limit silencioso)
- Batch de posiciones: max 100 IMEIs (no documentado, descubierto en produccion)
- Track history: max 7 dias por query, 3 meses lookback
- Formato timestamp: `yyyy-MM-dd HH:mm:ss` UTC (no ISO 8601)
- Codigo 1006 = rate limit, esperar 30s minimo

## Licencia

MIT - Ver [LICENSE](./LICENSE)
