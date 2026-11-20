# OpenGuard Kids Agent (bản dùng thử trên Windows)

Đây là chương trình chạy minh bạch trong tài khoản Windows đang sử dụng. Agent có biểu tượng ở khay hệ thống, cửa sổ trạng thái, chức năng ghép thiết bị, hiển thị chính sách đã ký, gửi tín hiệu kết nối mỗi 60 giây và lưu sự kiện cục bộ khi mất mạng.

Agent ghi nhận **tên ứng dụng đang ở trước màn hình và thời lượng sử dụng**. Agent không đọc tiêu đề cửa sổ, nội dung gõ, tin nhắn, tài liệu, ảnh màn hình hoặc tên miền. Bản dùng thử chưa chặn ứng dụng, lọc DNS, khóa màn hình hay lọc mạng. Nếu máy chủ gửi lệnh khóa/mở máy, agent chỉ hiển thị và báo rằng chức năng này chưa được triển khai.

## Cài đặt trên Windows

Mở PowerShell bằng tài khoản Windows thông thường sẽ sử dụng máy. Không chạy agent dưới dạng dịch vụ ẩn hoặc tài khoản SYSTEM.

```powershell
cd đường_dẫn_đến\OpenGuardKids\agent
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Mở `agent/.env` và điền các giá trị sau:

- `OGK_SERVER_URL`: địa chỉ HTTPS của máy chủ. Khi phát triển cục bộ chỉ dùng HTTP với `http://127.0.0.1:8000`.
- `OGK_POLICY_SIGNING_KEY`: phải giống giá trị `POLICY_SIGNING_KEY` trong cấu hình máy chủ. Đây là cách cấu hình cho môi trường thử nghiệm; hãy bảo vệ khóa bí mật này.
- `OGK_CERT_SHA256`: không bắt buộc. Nếu điền, đây là mã SHA-256 của chứng chỉ TLS máy chủ (bỏ dấu hai chấm); agent sẽ từ chối chứng chỉ khác.

Khởi động máy chủ và cập nhật cơ sở dữ liệu bằng migration. Trong API dành cho phụ huynh, tạo hồ sơ trẻ rồi tạo mã ghép thiết bị cho hồ sơ đó. Sau đó chạy agent:

```powershell
python -m ogk_agent.main
```

Nhập mã 8 chữ số vào cửa sổ agent. Thông tin đăng nhập thiết bị được Windows DPAPI bảo vệ và lưu trong hồ sơ người dùng hiện tại. Agent sẽ hiện thông báo lúc khởi động và luôn có biểu tượng ở khay hệ thống.

## Các bước xem thử

1. Trong API dành cho phụ huynh, tạo hồ sơ trẻ và mã ghép thiết bị.
2. Nhập mã vào agent. Kiểm tra thiết bị xuất hiện trong kết quả `/devices/mine`.
3. Tạo chính sách cho hồ sơ trẻ. Agent sẽ hiển thị phiên bản và quy tắc trong khoảng một phút. Nếu chữ ký HMAC không hợp lệ, agent từ chối chính sách và ghi lỗi.
4. Mở lần lượt một số ứng dụng. Khi có mạng, agent gửi tên ứng dụng và thời lượng sử dụng; không gửi tiêu đề cửa sổ hoặc tên miền.
5. Bấm **Xin thêm 15 phút**. Phụ huynh sẽ thấy yêu cầu để xem xét. Nếu phụ huynh duyệt, agent chỉ hiển thị lệnh và báo rằng chức năng thực thi chưa có.
6. Tạm dừng máy chủ. Agent sẽ báo lỗi kết nối và giữ sự kiện trong hàng đợi SQLite cục bộ để gửi lại khi kết nối phục hồi.

Dữ liệu cục bộ nằm ở `%LOCALAPPDATA%\OpenGuardKids`. Hàng đợi chỉ chứa thông tin sự kiện. Chỉ ghép agent trên thiết bị bạn có quyền quản lý và sau khi người sử dụng được thông báo rõ ràng.

## Cấu trúc mã nguồn

- `api/`: gọi API máy chủ và làm mới token thiết bị.
- `core/`: cấu hình, kiểm tra chữ ký chính sách và điều phối đồng bộ.
- `storage/`: lưu thông tin thiết bị và hàng đợi sự kiện cục bộ.
- `platform/windows/`: đọc tên ứng dụng đang hoạt động qua API Windows.
- `ui/`: cửa sổ trạng thái và biểu tượng ở khay hệ thống.
- `main.py`: điểm khởi chạy chương trình.

## Thuật ngữ trong mã nguồn

- **Agent**: chương trình trên máy Windows gửi trạng thái và hoạt động ứng dụng lên máy chủ.
- **Heartbeat**: tín hiệu định kỳ để máy chủ biết thiết bị còn kết nối.
- **Policy**: chính sách sử dụng do phụ huynh cấu hình.
- **Enrollment / ghép thiết bị**: liên kết agent với hồ sơ trẻ bằng mã 8 chữ số.
- **DPAPI**: tính năng Windows dùng để bảo vệ thông tin đăng nhập trong tài khoản người dùng hiện tại.
- **HMAC**: chữ ký dùng để kiểm tra chính sách có được máy chủ ký và không bị sửa đổi hay không.
- **Foreground app**: ứng dụng đang ở trước màn hình.
