import threading
import tkinter as tk
from tkinter import messagebox

from PIL import Image, ImageDraw
import pystray


class AgentUI:
    def __init__(self, settings, store, service):
        self.settings = settings
        self.store = store
        self.service = service
        self.root = tk.Tk()
        self.root.title("OpenGuard Kids")
        self.root.geometry("470x450")
        self.root.minsize(430, 380)
        self.root.protocol("WM_DELETE_WINDOW", self.hide_window)
        self.root.configure(bg="#f4f7fb")
        self._build_ui()
        self.icon = pystray.Icon("OpenGuardKids", self._make_icon(), "OpenGuard Kids", self._menu())
        self.icon.run_detached()
        self.root.after(700, self._startup_notice)
        self.root.after(1000, self._refresh)

    def _build_ui(self):
        frame = tk.Frame(self.root, padx=22, pady=18, bg="#f4f7fb")
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="OpenGuard Kids", font=("Segoe UI", 20, "bold"), fg="#17324d", bg="#f4f7fb").pack(anchor="w")
        tk.Label(frame, text="Chương trình hỗ trợ sử dụng máy • đang chạy trong phiên Windows này", font=("Segoe UI", 10), fg="#52667a", bg="#f4f7fb").pack(anchor="w", pady=(2, 14))
        self.status = tk.Label(frame, text="Đang khởi động…", font=("Segoe UI", 11, "bold"), fg="#40586f", bg="#e5edf5", padx=12, pady=10, anchor="w")
        self.status.pack(fill="x", pady=(0, 14))
        self.policy = tk.Label(frame, text="Chưa ghép thiết bị với hồ sơ trẻ", justify="left", anchor="nw", wraplength=410, font=("Segoe UI", 10), fg="#243c54", bg="white", padx=12, pady=12)
        self.policy.pack(fill="both", expand=True)
        controls = tk.Frame(frame, bg="#f4f7fb")
        controls.pack(fill="x", pady=(14, 0))
        self.more_time_button = tk.Button(controls, text="Xin thêm 15 phút", command=self._request_more_time, font=("Segoe UI", 10, "bold"), bg="#1769aa", fg="white", activebackground="#125689", relief="flat", padx=14, pady=9)
        self.more_time_button.pack(side="left")
        tk.Button(controls, text="Ghép thiết bị", command=self._show_enroll, font=("Segoe UI", 10), padx=10, pady=8).pack(side="right")
        self.log = tk.Text(frame, height=5, state="disabled", wrap="word", font=("Segoe UI", 9), bg="#edf2f7", relief="flat")
        self.log.pack(fill="x", pady=(12, 0))

    def _make_icon(self):
        image = Image.new("RGB", (64, 64), "#1769aa")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((10, 8, 54, 56), radius=12, fill="#ffffff")
        draw.arc((20, 16, 44, 40), start=180, end=360, fill="#1769aa", width=4)
        draw.rounded_rectangle((18, 29, 46, 49), radius=5, fill="#1769aa")
        draw.ellipse((30, 35, 34, 39), fill="#ffffff")
        return image

    def _menu(self):
        return pystray.Menu(
            pystray.MenuItem("Mở OpenGuard Kids", lambda _icon, _item: self.root.after(0, self.show_window)),
            pystray.MenuItem("Thoát chương trình", lambda _icon, _item: self.root.after(0, self.close)),
        )

    def _startup_notice(self):
        messagebox.showinfo("OpenGuard Kids đang chạy", "Chương trình hỗ trợ sử dụng máy đang hoạt động và có biểu tượng ở khay hệ thống.", parent=self.root)

    def show_window(self):
        self.root.deiconify()
        self.root.lift()

    def hide_window(self):
        # Cửa sổ được thu nhỏ; biểu tượng vẫn ở khay hệ thống để mở lại.
        self.root.withdraw()

    def log_line(self, message: str):
        self.log.configure(state="normal")
        self.log.insert("end", message + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def update_status(self, connected: bool, text: str):
        self.status.configure(text=text, fg="#126b43" if connected else "#8a4b0d", bg="#dff4e9" if connected else "#fff0d8")
        self.icon.title = f"OpenGuard Kids — {text}"

    def update_policy(self, policy: dict | None, version: int, usage_seconds: int):
        if not policy:
            body = "Đang chờ chính sách từ phụ huynh.\n\nChương trình chỉ ghi nhận tên ứng dụng đang ở trước màn hình và thời lượng sử dụng. Không đọc tiêu đề cửa sổ, nội dung gõ, tin nhắn, tài liệu, ảnh màn hình hoặc tên miền."
        else:
            restrictions = policy.get("restrictions", [])
            type_names = {"app": "Ứng dụng", "domain": "Tên miền"}
            action_names = {"allow": "Cho phép", "block": "Chặn"}
            lines = [
                f"Phiên bản chính sách: {version}",
                f"Giới hạn ngày thường: {policy.get('weekday_limit_minutes')} phút",
                f"Giới hạn cuối tuần: {policy.get('weekend_limit_minutes')} phút",
                f"Thời gian dùng ứng dụng hôm nay: {usage_seconds // 60} phút",
                "",
                "Quy tắc ứng dụng/trang web:",
            ]
            lines += [
                f"• {type_names.get(item['type'], item['type'])}: {item['value']} — {action_names.get(item['action'], item['action'])}"
                for item in restrictions[:8]
            ] or ["• Chưa có quy tắc bổ sung"]
            lines += ["", "Bản dùng thử chỉ hiển thị chính sách; chưa tự chặn ứng dụng hay khóa máy."]
            body = "\n".join(lines)
        self.policy.configure(text=body)

    def _request_more_time(self):
        self.more_time_button.configure(state="disabled")
        self._run_in_background(
            self.service.request_more_time,
            lambda _result: self._show_request_sent(),
            lambda error: self._show_request_error(error),
        )

    def _show_request_sent(self):
        self.more_time_button.configure(state="normal")
        messagebox.showinfo("Đã gửi yêu cầu", "Phụ huynh sẽ xem và phản hồi yêu cầu của em.", parent=self.root)

    def _show_request_error(self, error):
        self.more_time_button.configure(state="normal")
        messagebox.showerror("Chưa gửi được yêu cầu", str(error), parent=self.root)

    def _run_in_background(self, action, on_success, on_error):
        def run():
            try:
                result = action()
            except Exception as exc:
                self.root.after(0, on_error, exc)
            else:
                self.root.after(0, on_success, result)
        threading.Thread(target=run, name="ogk-request", daemon=True).start()

    def _show_enroll(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Ghép thiết bị")
        dialog.transient(self.root)
        dialog.grab_set()
        tk.Label(dialog, text="Nhập mã 8 chữ số do phụ huynh tạo:", padx=14, pady=10).pack()
        code = tk.Entry(dialog, width=18, justify="center", font=("Segoe UI", 14))
        code.pack(padx=14, pady=6)
        submit_button = tk.Button(dialog, text="Ghép thiết bị", padx=12, pady=6)
        submit_button.pack(pady=(8, 14))

        def submit():
            submit_button.configure(state="disabled")
            pairing_code = code.get().strip()
            self._run_in_background(
                lambda: self.service.enroll(pairing_code),
                lambda _result: dialog.destroy(),
                lambda error: self._show_enroll_error(dialog, submit_button, error),
            )

        submit_button.configure(command=submit)

    def _show_enroll_error(self, dialog, button, error):
        button.configure(state="normal")
        messagebox.showerror("Không ghép được thiết bị", str(error), parent=dialog)

    def _refresh(self):
        self.service.refresh_ui()
        self.root.after(1000, self._refresh)

    def close(self):
        self.service.stop()
        self.icon.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
