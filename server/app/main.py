
from fastapi import FastAPI
from app.routers.auth import router as auth_router
from app.routers.children import router as children_router
from app.routers.policies import router as policies_router

# Khởi tạo ứng dụng FastAPI
app = FastAPI(
    title="OpenGuardKids API",
    description="API quản lý và bảo vệ trẻ em",
    version="1.0.0"
    
)

app.include_router(auth_router)
app.include_router(children_router)
app.include_router(policies_router)


# Endpoint trang chủ
@app.get("/")
def root():
    return {
        "message": "Welcome to OpenGuardKids",
        "status": "running"
    }
