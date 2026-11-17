
import os #thư viện cho đọc biến môi trường
from pathlib import Path
from dotenv import load_dotenv

# Nạp .env của thư mục server dù Uvicorn được chạy từ server hay thư mục gốc.
SERVER_DIR = Path(__file__).resolve().parents[2]
load_dotenv(SERVER_DIR / ".env")
# Lấy địa chỉ Database
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./openguardkids.db"
)

# Tạo khóa bằng: python -c "import secrets; print(secrets.token_urlsafe(48))"
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
