# Quyền riêng tư và dữ liệu

Chỉ thu thập siêu dữ liệu sử dụng. Không thu thập URL đầy đủ, tiêu đề cửa sổ, nội dung nhập, tin nhắn, tài liệu hay ảnh màn hình.

| Trường dữ liệu | Mục đích | Thời hạn lưu | Ai xem được |
|---|---|---|---|
| `users.email` (AES-GCM), `email_lookup` (SHA-256) | Đăng nhập parent/child-view và tra cứu duy nhất không cần lưu email plaintext | Đến khi xóa tài khoản | Email giải mã chỉ hiển thị cho chủ tài khoản; lookup chỉ dùng nội bộ |
| `users.hashed_password` | Xác minh đăng nhập; Argon2id | Đến khi đổi/xóa | Hệ thống xác thực, không hiển thị |
| `children.name`, `date_of_birth` (AES-GCM); `timezone_name` | Hồ sơ và diễn giải lịch theo giờ địa phương | Đến khi xóa hồ sơ | Phụ huynh sở hữu và trẻ được cấp tài khoản xem |
| `devices.name` (AES-GCM), `device_fingerprint` (SHA-256), `os_version`, `last_seen_at` | Ghép thiết bị và phân phối chính sách | Đến khi gỡ thiết bị | Phụ huynh sở hữu và thiết bị tương ứng |
| `activities.ts, device_id, child_id, type, subject, duration_sec, policy_id, event_id` | Báo cáo, thời lượng, tên app/miền, chống ghi trùng | 90 ngày | Phụ huynh sở hữu và trẻ liên quan |
| `policies`, `policy_schedules`, `restrictions` | Cấu hình hạn mức, lịch, quy tắc và giải thích hành động | Đến khi xóa hồ sơ | Phụ huynh sở hữu, trẻ liên quan, thiết bị áp dụng |
| `child_requests` | Gửi và phản hồi yêu cầu của trẻ | 90 ngày | Phụ huynh sở hữu và trẻ liên quan |
| `audit_logs.actor_user_id, child_id, action, old_values, new_values` (AES-GCM), `ip_address`, `created_at` | Giải trình thay đổi và phản hồi | 90 ngày | Phụ huynh sở hữu và trẻ liên quan |
| `device_tokens.token_hash, token_type, expires_at, revoked_at` | Xác thực thiết bị; token thô không lưu | Đến hạn hoặc thu hồi | Hệ thống xác thực |
| `device_commands` | Gửi lệnh và chống thực thi lặp | 90 ngày sau khi kết thúc | Phụ huynh sở hữu, thiết bị nhận lệnh |
| `device_enrollments.pairing_code_hash, status, expires_at` | Ghép thiết bị; mã gốc không lưu | Sau khi dùng/hết hạn | Phụ huynh tạo mã và hệ thống |
| `user_sessions.user_id, jti_hash, csrf_hash, expires_at, revoked_at` | Phiên đăng nhập có thể thu hồi và chống CSRF; chỉ lưu hash token/CSRF | 12 giờ; bản ghi hết hạn dọn sau 90 ngày | Hệ thống xác thực; chủ tài khoản đăng xuất được |
| `login_attempts.ip_key, failures, request_count, window_started_at, locked_until` | Giới hạn đăng nhập theo IP và khóa tạm theo tổ hợp IP/tài khoản; khóa được băm SHA-256 | Dọn sau 1 ngày không hoạt động | Hệ thống xác thực |

`DELETE /children/{child_id}/data` xóa hoạt động, yêu cầu, nhật ký và token/lệnh thiết bị trên máy chủ. Agent Windows hiện có lưu hàng đợi sự kiện cục bộ khi mất mạng, nhưng chưa nhận lệnh xóa bộ đệm từ máy chủ. Vì vậy, xóa dữ liệu trên máy chủ hiện chưa tự xóa hàng đợi đang chờ trên agent. Hành động xóa phía máy chủ được ghi lại bằng một bản ghi audit mới, không giữ lại các nhật ký audit cũ.

Không gửi dữ liệu tới dịch vụ bên thứ ba. Cấu hình thật cần TLS, khóa từ biến môi trường hoặc DPAPI, ACL phù hợp và thử nghiệm chỉ trên thiết bị được cho phép.

`DATA_ENCRYPTION_KEY` phải được sao lưu và giữ ổn định; thay khóa mà không giải mã/mã hóa lại sẽ làm mất khả năng đọc các trường mã hóa. Migrations mã hóa dữ liệu hiện có cần khóa này.
