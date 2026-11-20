
from contextlib import asynccontextmanager
import asyncio
from fastapi import FastAPI
from app.routers.auth import router as auth_router
from app.routers.children import router as children_router
from app.routers.policies import router as policies_router
from app.routers.activities import router as activities_router
from app.routers.requests import router as requests_router
from app.routers.restrictions import router as restrictions_router
from app.routers.devices import router as devices_router
from app.models import Activity, AuditLog, ChildRequest, DeviceCommand, DeviceToken, DeviceEnrollment, UserSession, LoginAttempt
from app.core.database import SessionLocal
from app.core.security import validate_encryption_configuration
from datetime import datetime, timedelta, timezone

@asynccontextmanager
async def lifespan(_app: FastAPI):
    validate_encryption_configuration()
    await purge_expired_data()
    task = asyncio.create_task(_retention_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


async def _retention_loop():
    while True:
        await asyncio.sleep(24 * 60 * 60)
        try:
            await purge_expired_data()
        except Exception:
            # Keep the scheduled task alive; the next daily pass retries cleanup.
            continue


async def purge_expired_data():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cutoff = now - timedelta(days=90)
    db = SessionLocal()
    try:
        db.query(Activity).filter(Activity.ts < cutoff).delete(synchronize_session=False)
        db.query(DeviceCommand).filter(DeviceCommand.status.in_(["pending", "delivered"]), DeviceCommand.expires_at < now).update({"status": "expired"}, synchronize_session=False)
        db.query(DeviceEnrollment).filter(DeviceEnrollment.status == "pending", DeviceEnrollment.expires_at < now).update({"status": "expired"}, synchronize_session=False)
        db.query(ChildRequest).filter(ChildRequest.created_at < cutoff).delete(synchronize_session=False)
        db.query(AuditLog).filter(AuditLog.created_at < cutoff).delete(synchronize_session=False)
        db.query(DeviceCommand).filter(DeviceCommand.created_at < cutoff, DeviceCommand.status.in_(["executed", "failed", "expired"])).delete(synchronize_session=False)
        db.query(DeviceToken).filter((DeviceToken.expires_at < now) | DeviceToken.revoked_at.isnot(None)).delete(synchronize_session=False)
        db.query(DeviceEnrollment).filter(DeviceEnrollment.created_at < cutoff, DeviceEnrollment.status.in_(["used", "expired", "revoked"])).delete(synchronize_session=False)
        db.query(UserSession).filter((UserSession.expires_at < now) | UserSession.revoked_at.isnot(None)).delete(synchronize_session=False)
        db.query(LoginAttempt).filter(LoginAttempt.updated_at < now - timedelta(days=1)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


# Khởi tạo ứng dụng FastAPI
app = FastAPI(
    title="OpenGuardKids API",
    description="API quản lý và bảo vệ trẻ em",
    version="1.0.0",
    lifespan=lifespan,
    
)

@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

app.include_router(auth_router)
app.include_router(children_router)
app.include_router(policies_router)
app.include_router(activities_router)
app.include_router(requests_router)
app.include_router(restrictions_router)
app.include_router(devices_router)


# Endpoint trang chủ
@app.get("/")
def root():
    return {
        "message": "Welcome to OpenGuardKids",
        "status": "running"
    }
