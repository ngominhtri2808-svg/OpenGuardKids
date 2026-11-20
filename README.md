# OpenGuardKids

OpenGuardKids là công cụ hỗ trợ phụ huynh minh bạch. Kho mã nguồn hiện có máy chủ API FastAPI và chương trình agent dùng thử trên Windows, hiển thị ở khay hệ thống. Bản hiện tại chưa có dịch vụ Windows chạy nền, chức năng cưỡng chế giới hạn, bộ lọc DNS hoặc trang web quản lý dành cho phụ huynh và trẻ.

## Công nghệ

- Python, FastAPI và SQLAlchemy
- SQLite và Alembic
- JWT và Argon2
- Agent Windows dùng Tkinter, `pystray` và SQLite

## Khởi động máy chủ API

```sh
cd server
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env       # Windows: copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Trong `server/.env`, hãy đặt hai khóa ngẫu nhiên riêng biệt, mỗi khóa dài ít nhất 32 ký tự: `JWT_SECRET_KEY` và `POLICY_SIGNING_KEY`. Tạo `DATA_ENCRYPTION_KEY` bằng lệnh trong `.env.example`. Khi đăng nhập hoặc đăng ký, máy chủ cấp cookie phiên 12 giờ có cờ HttpOnly và cookie CSRF để đọc từ trình duyệt. Các yêu cầu thay đổi dữ liệu dùng xác thực cookie phải gửi cùng giá trị CSRF trong tiêu đề `X-CSRF-Token`. Ứng dụng API vẫn có thể dùng bearer token.

Chỉ đặt `SESSION_COOKIE_SECURE=false` khi phát triển cục bộ qua HTTP. Môi trường thật phải dùng TLS. HMAC của chính sách hiện dùng khóa chung giữa máy chủ và agent; cần thiết kế cách phân phối khóa an toàn trước khi đưa vào sử dụng thực tế.

Giữ `DATA_ENCRYPTION_KEY` ổn định và sao lưu an toàn. Nếu thay khóa, email tài khoản, tên/ngày sinh trẻ, tên thiết bị và dữ liệu audit đã mã hóa sẽ không đọc được. Phải cấu hình khóa trước khi chạy migration mã hóa dữ liệu cũ.

Để chạy HTTPS trong môi trường thử nghiệm, cung cấp chứng chỉ và khóa TLS rồi chạy:

```sh
uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-certfile /đường/dẫn/fullchain.pem --ssl-keyfile /đường/dẫn/privkey.pem
```

Có thể kết thúc TLS ở reverse proxy được cập nhật thường xuyên khi triển khai thực tế. Chỉ tin cậy các proxy đã cấu hình, không mở API ra Internet bằng HTTP thuần. Sao lưu SQLite bằng API sao lưu trực tuyến (hoặc lệnh `.backup` của `sqlite3`) để bao gồm dữ liệu trong WAL; bảo vệ bản sao lưu và cả ba khóa bí mật.

Tài liệu API có ở `/docs`. Các nhóm API gồm xác thực phụ huynh, tài khoản xem của trẻ, ghép thiết bị và token, heartbeat, lệnh WebSocket, chính sách/lịch, nhận sự kiện và báo cáo hoạt động, yêu cầu thêm thời gian, xem nhật ký và xóa dữ liệu hoạt động phía máy chủ. API chỉ nhận metadata; trường `subject` của sự kiện phải là tên ứng dụng hoặc tên miền đăng ký, không được là URL đầy đủ.

## Agent Windows

Hướng dẫn cài đặt và sử dụng agent bằng tiếng Việt nằm trong [agent/README.md](agent/README.md). Agent ghi nhận tên ứng dụng đang ở trước màn hình cùng thời lượng sử dụng, nhưng chưa thực thi giới hạn và không thu thập tên miền. Agent là chương trình hiển thị trong phiên người dùng; chưa phải Windows service.

Các phần dự án còn thiếu gồm chức năng chặn ứng dụng, bộ lọc DNS, phân loại tên miền/SafeSearch, bảng điều khiển web cho phụ huynh và trẻ, cùng quy trình xóa bộ đệm của agent khi phụ huynh xóa dữ liệu. Máy chủ hiện có cookie phiên kèm CSRF, giới hạn đăng nhập theo IP, tác vụ dọn dữ liệu định kỳ và mã hóa AES-GCM cho một số dữ liệu nhạy cảm.

Chỉ cài agent trên thiết bị bạn có quyền quản lý và thông báo rõ cho người sử dụng.
