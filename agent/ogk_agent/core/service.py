import logging
import threading
import time

class AgentService:
    def __init__(self, settings, store, api, ui=None):
        self.settings = settings
        self.store = store
        self.api = api
        self.ui = ui
        self.credentials = store.credentials()
        self.policy = store.get("policy")
        self.policy_version = int(self.policy.get("version", 0)) if self.policy else 0
        self.sample = None
        self._stop = threading.Event()
        self._worker = None
        self._connected = False
        self._last_error = "Chưa kết nối"
        self._last_heartbeat = 0.0
        self._last_sample = 0.0
        if self.policy:
            from .security import verify_policy
            if not verify_policy(self.policy, settings.policy_signing_key):
                self.policy = None
                self.policy_version = 0
                self.store.set("policy", None)
                self._last_error = "Chính sách đã lưu không qua được kiểm tra chữ ký"

    def set_ui(self, ui):
        self.ui = ui

    def start(self, sampler):
        self.sample = sampler
        self._worker = threading.Thread(target=self._run, name="ogk-sync", daemon=True)
        self._worker.start()

    def _run(self):
        while not self._stop.is_set():
            now = time.monotonic()
            # Chỉ bắt đầu ghi nhận ứng dụng sau khi người dùng đã ghép agent
            # với hồ sơ trẻ; không tạo hàng đợi hoạt động trước khi ghép.
            if self.credentials and self.sample and now - self._last_sample >= self.settings.sample_seconds:
                try:
                    self.sample.sample_once()
                except Exception:
                    logging.exception("Không đọc được ứng dụng đang hoạt động")
                self._last_sample = now
            if self.credentials:
                try:
                    self._sync_once()
                    self._connected = True
                    self._last_error = "Đã đồng bộ với máy chủ"
                except Exception as exc:
                    logging.exception("Đồng bộ agent gặp lỗi")
                    self._connected = False
                    self._last_error = str(exc)
            else:
                self._connected = False
                self._last_error = "Chưa ghép thiết bị"
            self._stop.wait(2)

    def _sync_once(self):
        now = time.monotonic()
        pending = self.store.pending_events()
        if pending:
            child_id = self.credentials.get("child_id")
            if not child_id:
                raise RuntimeError("Server chưa trả child_id; hãy ghép lại thiết bị sau khi cập nhật server")
            self.api.upload_events(self.credentials, [{**event, "child_id": child_id} for event in pending])
            self.store.acknowledge_events([event["event_id"] for event in pending])
            self.store.save_credentials(self.credentials)
        if now - self._last_heartbeat >= self.settings.heartbeat_seconds:
            usage = self.sample.usage_today_sec if self.sample else 0
            response = self.api.heartbeat(self.credentials, self.policy_version, usage)
            self.store.save_credentials(self.credentials)
            self._last_heartbeat = now
            if response.get("policy_changed"):
                self._accept_policy(response.get("policy"))
            for command in response.get("commands", []):
                self._show_command(command)

    def _accept_policy(self, policy):
        from .security import verify_policy
        if not verify_policy(policy, self.settings.policy_signing_key):
            raise RuntimeError("Chữ ký policy không hợp lệ; agent từ chối chính sách")
        self.policy = policy
        self.policy_version = int(policy["version"])
        self.store.set("policy", policy)
        self._log(f"Đã nhận chính sách phiên bản {self.policy_version} và xác minh chữ ký")

    def enroll(self, code: str):
        if len(code) != 8 or not code.isdigit():
            raise ValueError("Mã ghép đôi phải gồm 8 chữ số")
        credentials = self.api.enroll(code)
        self.credentials = credentials
        self.store.save_credentials(credentials)
        self._last_heartbeat = 0
        self._log(f"Thiết bị đã ghép thành công: {credentials['device_id']}")

    def request_more_time(self):
        if not self.credentials:
            raise RuntimeError("Hãy ghép thiết bị trước")
        result = self.api.request_more_time(self.credentials)
        self.store.save_credentials(self.credentials)
        self._log(f"Đã gửi yêu cầu xin thêm {result['requested_minutes']} phút tới phụ huynh")

    def _show_command(self, command: dict):
        command_type = command.get("command_type", "command")
        messages = {
            "add_time": "Phụ huynh đã duyệt yêu cầu thêm thời gian. Bản dùng thử chưa áp dụng thay đổi vào giới hạn sử dụng.",
            "lock": "Phụ huynh yêu cầu khóa máy. Bản dùng thử chưa thực hiện khóa máy.",
            "unlock": "Phụ huynh yêu cầu mở khóa máy. Bản dùng thử chưa thực hiện mở khóa máy.",
        }
        explanation = messages.get(command_type, f"Có lệnh mới ({command_type}); bản dùng thử chưa thực hiện lệnh này.")
        self._log(explanation)
        try:
            self.api.command_result(self.credentials, command, explanation)
        except Exception as exc:
            self._log(f"Chưa gửi được phản hồi lệnh: {exc}")

    def refresh_ui(self):
        if not self.ui:
            return
        status = self._last_error
        self.ui.update_status(self._connected, status)
        self.ui.update_policy(self.policy, self.policy_version, self.sample.usage_today_sec if self.sample else 0)

    def _log(self, message):
        logging.info(message)
        if self.ui:
            self.ui.root.after(0, self.ui.log_line, message)

    def stop(self):
        self._stop.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=3)
        if self.sample:
            self.sample.stop()
        self.api.close()
