import hashlib
import platform
import uuid

import httpx


def device_fingerprint() -> str:
    """Tạo mã nhận diện ổn định; máy chủ chỉ lưu bản băm SHA-256 của mã này."""
    if platform.system() == "Windows":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
            machine_guid, _ = winreg.QueryValueEx(key, "MachineGuid")
        return f"windows:{machine_guid}"
    return f"dev:{uuid.getnode():012x}"


def operating_system_version() -> str:
    return f"{platform.system()} {platform.release()} {platform.version()}"[:100]


class ApiClient:
    def __init__(self, settings):
        self.settings = settings
        self.client = httpx.Client(base_url=settings.server_url, timeout=12, verify=True)
        self._pinned_certificate: str | None = None

    def close(self):
        self.client.close()

    def _check_certificate_pin(self, response: httpx.Response):
        expected = self.settings.certificate_sha256
        if not expected:
            return
        stream = response.extensions.get("network_stream")
        ssl_object = stream.get_extra_info("ssl_object") if stream else None
        if ssl_object is None:
            raise RuntimeError("Không đọc được certificate để kiểm tra pin")
        actual = hashlib.sha256(ssl_object.getpeercert(binary_form=True)).hexdigest()
        if actual.lower() != expected.lower():
            raise RuntimeError("Certificate của server không khớp pin cấu hình")
        self._pinned_certificate = actual

    def _request(self, method: str, path: str, **kwargs):
        response = self.client.request(method, path, **kwargs)
        self._check_certificate_pin(response)
        return response

    def _authorized_request(self, credentials: dict, method: str, path: str, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        headers["Authorization"] = f"Bearer {credentials['access_token']}"
        response = self._request(method, path, headers=headers, **kwargs)
        if response.status_code == 401:
            credentials.update(self.refresh(credentials["refresh_token"]))
            headers["Authorization"] = f"Bearer {credentials['access_token']}"
            response = self._request(method, path, headers=headers, **kwargs)
        response.raise_for_status()
        return response

    def enroll(self, code: str) -> dict:
        response = self._request("POST", "/enroll", json={
            "code": code,
            "device_fingerprint": device_fingerprint(),
            "device_name": platform.node()[:100] or "Windows PC",
            "os_version": operating_system_version(),
        })
        response.raise_for_status()
        return response.json()

    def refresh(self, refresh_token: str) -> dict:
        response = self._request("POST", "/token/refresh", json={"refresh_token": refresh_token})
        response.raise_for_status()
        return response.json()

    def heartbeat(self, credentials: dict, policy_version: int, quota_used_sec: int) -> dict:
        response = self._authorized_request(
            credentials, "POST", "/heartbeat",
            json={"policy_version": policy_version, "quota_used_sec": quota_used_sec, "is_locked": False},
        )
        return response.json()

    def upload_events(self, credentials: dict, events: list[dict]):
        if not events:
            return
        self._authorized_request(credentials, "POST", f"/devices/{credentials['device_id']}/events", json=events)

    def request_more_time(self, credentials: dict):
        response = self._authorized_request(
            credentials, "POST", f"/devices/{credentials['device_id']}/requests",
            json={"requested_minutes": 15},
        )
        return response.json()

    def command_result(self, credentials: dict, command: dict, error: str):
        self._authorized_request(
            credentials, "POST", f"/commands/{command['id']}/result",
            json={"status": "failed", "error_message": error[:500]},
        )
