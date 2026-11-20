from dataclasses import dataclass
import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv


AGENT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(AGENT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    server_url: str
    policy_signing_key: str
    certificate_sha256: str
    app_name: str = "OpenGuardKids"
    heartbeat_seconds: int = 60
    sample_seconds: int = 5


def load_settings() -> Settings:
    url = os.getenv("OGK_SERVER_URL", "https://127.0.0.1:8443").rstrip("/")
    parsed_url = urlparse(url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
        raise ValueError("OGK_SERVER_URL phải là địa chỉ bắt đầu bằng http:// hoặc https://.")
    if parsed_url.scheme == "http" and parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Chỉ được dùng HTTP khi máy chủ đang chạy trên máy này (localhost).")
    return Settings(
        server_url=url,
        policy_signing_key=os.getenv("OGK_POLICY_SIGNING_KEY", ""),
        certificate_sha256=os.getenv("OGK_CERT_SHA256", "").replace(":", "").lower(),
    )
