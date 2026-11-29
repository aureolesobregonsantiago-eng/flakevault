"""Pro licensing via Polar license keys (Polar = merchant of record).

Free tier needs nothing. Pro features need FLAKEVAULT_LICENSE_KEY.
The key is checked against Polar's public validate endpoint; the result is
cached for 24h, with a 7-day offline grace so a Polar outage never breaks CI.
Only the license key and org id are sent -- never test data.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

POLAR_VALIDATE_URL = "https://api.polar.sh/v1/customer-portal/license-keys/validate"
# Santiago fills this in after creating his Polar organization (see DEPLOY.md).
POLAR_ORG_ID = os.environ.get("FLAKEVAULT_POLAR_ORG_ID", "REPLACE_WITH_POLAR_ORG_UUID")
CACHE_TTL = 24 * 3600
GRACE = 7 * 24 * 3600


def _polar_validate(key: str, org_id: str, timeout: float = 5.0) -> bool:
    body = json.dumps({"key": key, "organization_id": org_id}).encode()
    req = urllib.request.Request(POLAR_VALIDATE_URL, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "flakevault/0.1 (+https://github.com/flakevault)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
            return resp.status == 200 and data.get("status") == "granted"
    except urllib.error.HTTPError as e:
        if e.code in (404, 422):   # unknown / revoked / disabled / expired key
            return False
        raise


def is_pro(cache_path: str | None = None, validator=_polar_validate, now=None) -> bool:
    key = os.environ.get("FLAKEVAULT_LICENSE_KEY", "").strip()
    if not key:
        return False
    now = now or time.time()
    cache = {}
    if cache_path and os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as f:
                cache = json.load(f)
        except (OSError, ValueError):
            cache = {}
    fp = key[-8:]  # store only a key suffix, never the full key
    if cache.get("fp") == fp and cache.get("valid") and now - cache.get("ts", 0) < CACHE_TTL:
        return True
    try:
        valid = validator(key, POLAR_ORG_ID)
    except Exception:  # network/outage: honour recent successful validation
        return bool(cache.get("fp") == fp and cache.get("valid") and now - cache.get("ts", 0) < GRACE)
    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump({"fp": fp, "valid": valid, "ts": now}, f)
    return valid
