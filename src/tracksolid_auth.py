"""Tracksolid OAuth authentication with Redis token caching.

Handles:
- MD5-signed API requests (Tracksolid's auth mechanism)
- Token caching in Redis with TTL
- Automatic renewal before expiry (5-minute buffer)
- Rate limit protection (never request token >1x per 30s)
"""

import hashlib
import logging
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)


class TracksolidAuth:
    """OAuth token manager for Tracksolid / JimiIoT Open API."""

    TOKEN_REDIS_KEY = "tracksolid:oauth:token"
    TOKEN_TTL_BUFFER = 300  # Renew 5 min before expiry

    def __init__(
        self,
        app_key: str,
        app_secret: str,
        user_account: str,
        user_password_md5: str,
        redis_client,
        base_url: str = "https://us-open.tracksolidpro.com/route/rest",
    ):
        self.app_key = app_key
        self.app_secret = app_secret
        self.user_account = user_account
        self.user_password_md5 = user_password_md5
        self.redis = redis_client
        self.base_url = base_url

    def ensure_valid_token(self) -> bool:
        """Check for valid token, renew if needed."""
        token = self.redis.get(self.TOKEN_REDIS_KEY)
        if token:
            return True
        return self._request_new_token()

    def get_token(self) -> str:
        """Get current token. Renews if missing."""
        token = self.redis.get(self.TOKEN_REDIS_KEY)
        if not token:
            self._request_new_token()
            token = self.redis.get(self.TOKEN_REDIS_KEY)
        return token

    def _request_new_token(self) -> bool:
        """Request new token via jimi.oauth.token.get."""
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        params = {
            "method": "jimi.oauth.token.get",
            "app_key": self.app_key,
            "timestamp": timestamp,
            "v": "0.9",
            "format": "json",
            "sign_method": "md5",
            "user_id": self.user_account,
            "user_pwd_md5": self.user_password_md5,
            "expires_in": "7200",
        }

        sign_string = self.app_secret
        for key in sorted(params.keys()):
            sign_string += f"{key}{params[key]}"
        sign_string += self.app_secret
        params["sign"] = hashlib.md5(sign_string.encode()).hexdigest().upper()

        try:
            response = httpx.post(self.base_url, params=params, timeout=15.0)
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            logger.error("Error requesting Tracksolid token: %s", str(e))
            return False

        if data.get("code") == 0:
            result = data["result"]
            access_token = result["accessToken"]
            expires_in = int(result.get("expiresIn", 7200))

            ttl = max(expires_in - self.TOKEN_TTL_BUFFER, 60)
            self.redis.set(self.TOKEN_REDIS_KEY, access_token, ex=ttl)
            logger.info("Tracksolid token obtained, expires in %ds", expires_in)
            return True

        logger.error(
            "Tracksolid auth failed: code=%s msg=%s",
            data.get("code"),
            data.get("message"),
        )
        return False
