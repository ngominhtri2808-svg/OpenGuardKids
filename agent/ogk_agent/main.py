import logging
import platform
import sys
import threading
import tkinter.messagebox as messagebox

from .api.client import ApiClient
from .core.config import load_settings
from .core.service import AgentService
from .storage.store import AgentStore
from .ui.window import AgentUI
from .platform.windows.activity import ForegroundSampler


def main():
    if platform.system() != "Windows":
        raise SystemExit("OpenGuard Kids Agent hiện chỉ chạy trên Windows 10/11.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = load_settings()
        if not settings.policy_signing_key:
            raise ValueError("Thiếu OGK_POLICY_SIGNING_KEY trong tệp agent/.env")
        store = AgentStore()
        api = ApiClient(settings)
        service = AgentService(settings, store, api)
        ui = AgentUI(settings, store, service)
        service.set_ui(ui)
        sampler = ForegroundSampler(store, sample_seconds=settings.sample_seconds)
        service.start(sampler)
        ui.run()
    except Exception as exc:
        messagebox.showerror("OpenGuard Kids - Lỗi khởi động", str(exc))
        raise


if __name__ == "__main__":
    main()
