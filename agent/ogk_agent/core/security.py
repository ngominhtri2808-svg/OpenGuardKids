import hashlib
import hmac
import json


def verify_policy(policy: dict, signing_key: str) -> bool:
    if not signing_key or not isinstance(policy, dict):
        return False
    signature = policy.get("signature")
    if not isinstance(signature, str):
        return False
    payload = {key: value for key, value in policy.items() if key not in {"id", "signature"}}
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    expected = hmac.new(signing_key.encode("utf-8"), canonical, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)
