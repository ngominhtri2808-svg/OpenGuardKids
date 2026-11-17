# Chạy Alembic trong VS Code với Git Bash

## Mở terminal đúng thư mục

Trong VS Code, chọn **Terminal → New Terminal**, chọn profile **Git Bash**, rồi chạy:

```bash
cd /g/OpenGuardKids/server
source ../.venv/Scripts/activate
```

Nếu virtual environment của bạn nằm ở vị trí khác, hãy thay đường dẫn `../.venv/Scripts/activate` bằng đường dẫn thực tế. Có thể kiểm tra Python đang dùng bằng:

```bash
which python
python --version
```

## Tạo migration đầu tiên

Sau khi đã hoàn tất chỉnh sửa các Model, tạo migration từ metadata hiện tại:

```bash
python -m alembic revision --autogenerate -m "initial schema"
```

Alembic sẽ tạo một file mới trong `alembic/versions/`. Mở và đọc file đó trước khi áp dụng. Xác nhận nó tạo đủ bảng, khóa ngoại và constraint mong muốn; autogenerate có thể bỏ sót hoặc không suy luận được một số thay đổi.

Áp dụng migration vào SQLite:

```bash
python -m alembic upgrade head
```

Kiểm tra revision hiện tại:

```bash
python -m alembic current
```

## Khi sửa Model về sau

Mỗi lần thay đổi cấu trúc Model, tạo migration mới, đọc lại file được sinh, rồi mới chạy `upgrade head`:

```bash
python -m alembic revision --autogenerate -m "describe the schema change"
python -m alembic upgrade head
```

Không sửa migration đã được dùng chung hoặc đã triển khai; hãy tạo migration mới. Trước khi chạy migration trên database có dữ liệu quan trọng, hãy sao lưu database. Với SQLite, cấu hình này bật batch mode để hỗ trợ các thay đổi bảng mà SQLite không thể thực hiện bằng `ALTER TABLE` thông thường.
