# Tracksolid Open API Protocol Reference

Tracksolid (by JimiIoT/Concox) is a GPS fleet tracking platform. Their Open API uses HTTP POST with MD5-signed parameters. This document covers the practical aspects.

## Authentication

Tracksolid uses a custom OAuth flow:

1. Request token via `jimi.oauth.token.get` with MD5-signed params
2. Token is valid for ~2 hours (7200s)
3. Cache token in Redis with TTL (renew 5 min before expiry)
4. **Never request token more than once per 30 seconds** (rate limit code 1006)

### MD5 Signing

All requests are signed:

```
sign_string = app_secret + sorted_key_value_pairs + app_secret
sign = MD5(sign_string).upper()
```

Example: if params are `{method: "x", app_key: "y"}` and secret is `"sec"`:

```
sign_string = "sec" + "app_key" + "y" + "method" + "x" + "sec"
sign = MD5(sign_string).hexdigest().upper()
```

## Base URL

Regional endpoints:
- US: `https://us-open.tracksolidpro.com/route/rest`
- EU: `https://eu-open.tracksolidpro.com/route/rest`

All requests are POST with params as query parameters.

## Common Endpoints

### Device Positions (batch)

```
method: jimi.device.location.get
params: imeis (comma-separated, max 100), map_type (GOOGLE|BAIDU)
```

Returns: lat, lng, speed, course, altitude, gpsTime, serverTime, acc, satellite, gsm, mileage.

### Track History

```
method: jimi.device.track.list
params: imei, begin_time, end_time, map_type
```

Constraints:
- Max 7 days per query
- Max 3 months lookback
- Timestamp format: `yyyy-MM-dd HH:mm:ss` (UTC)

### Track Mileage

```
method: jimi.device.track.mileage
params: imei, begin_time, end_time
```

Returns: accumulated distance in km.

### Geofence Create

```
method: jimi.open.device.fence.create
params: imei, fence_name, fence_type (circle|polygon), points
```

Points format:
- Circle: `lat,lng,radius_meters`
- Polygon: `lat1,lng1;lat2,lng2;lat3,lng3`

### Geofence Delete

```
method: jimi.open.device.fence.delete
params: imei, fence_id
```

### Send Command

```
method: jimi.open.instruction.send
params: imei, inst_param_json
```

inst_param_json is a JSON string with: inst_id, inst_template, params[], is_cover.

Common commands: motor cutoff, status query, device reset.

### Command Result

```
method: jimi.open.instruction.result
params: imei
```

Poll for command response. Timeout after ~5 minutes.

### Alarm List

```
method: jimi.device.alarm.list
params: imei, begin_time, end_time
```

Alarm types:
- 6: Speed violation (terminal-side)
- 41: Sudden acceleration
- 48: Sudden braking
- ACC_ON / ACC_OFF: Ignition events
- in / out: Geofence entry/exit

### Sub-accounts (Distributor Mode)

```
method: jimi.user.child.list
params: target (parent account)
```

Returns child accounts with: account, name, type, enabledFlag, userId.

## Rate Limiting

- Response code 1006 = rate limited
- Wait at least 30 seconds before retrying
- No official rate limit documentation (empirically determined)
- Batch positions: max 100 IMEIs per call

## Response Format

All responses follow:

```json
{
  "code": 0,
  "message": "success",
  "result": { ... }
}
```

Common codes:
- 0: Success
- 1001: Invalid parameters
- 1003: Unauthorized
- 1006: Rate limited
- 1009: Token expired

## Device Status Determination

From position data, determine device state:

```
if speed > 3 km/h:         "moving"
elif acc == true:           "idle" (engine on, not moving)
elif positionType == "offline": "offline"
else:                       "stopped"
```

## Connection Resilience

Tracksolid's API can timeout or rate-limit without clear error codes. Recommended:

1. **Circuit breaker** (Redis-backed): open after 5 failures, 60s recovery
2. **Exponential backoff**: 2s initial, 30s max, 2s jitter
3. **Rate limit detection**: code 1006 triggers explicit 30s wait
4. **Token caching**: never re-auth more than once per 30s
5. **Batch optimization**: always use max batch size (100 IMEIs)
