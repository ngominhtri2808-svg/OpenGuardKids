import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status, Header, WebSocket, WebSocketDisconnect, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import create_device_token, hash_secret, decode_access_token
from app.dependencies.auth import get_current_parent
from app.dependencies.database import get_db
from app.core.database import SessionLocal
from app.models import AuditLog, Child, Device, DeviceCommand, DeviceEnrollment, DeviceToken
from app.models.user import User
from app.schemas.device import (EnrollmentCode, DeviceEnroll, DeviceTokenPair, TokenRefresh, HeartbeatIn, CommandResult, DeviceRead)
from app.services.policy_service import get_effective_policy, policy_signature_payload

router = APIRouter(tags=["Devices"])

class CommandCreate(BaseModel):
    command_type: str
    idempotency_key: str = Field(min_length=1, max_length=100)

def _utc_naive(value: datetime) -> datetime:
    return value.astimezone(timezone.utc).replace(tzinfo=None)

def _issue_pair(db: Session, device: Device) -> DeviceTokenPair:
    now = datetime.now(timezone.utc)
    access_exp = now + timedelta(minutes=15)
    refresh_exp = now + timedelta(days=30)
    access = create_device_token(device_id=device.id, token_type="access", expires_at=access_exp)
    refresh = create_device_token(device_id=device.id, token_type="refresh", expires_at=refresh_exp)
    now_naive = _utc_naive(now)
    # Retain only the latest pair for each device; refresh is single-use.
    db.query(DeviceToken).filter(DeviceToken.device_id == device.id, DeviceToken.revoked_at.is_(None)).update({"revoked_at": now_naive}, synchronize_session=False)
    db.add_all([
        DeviceToken(device_id=device.id, token_hash=hash_secret(access), token_type="access", expires_at=_utc_naive(access_exp)),
        DeviceToken(device_id=device.id, token_hash=hash_secret(refresh), token_type="refresh", expires_at=_utc_naive(refresh_exp)),
    ])
    return DeviceTokenPair(device_id=device.id, child_id=device.child_id, access_token=access, refresh_token=refresh)

def _device_from_access(db: Session, token: str) -> Device:
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Token thiết bị không hợp lệ hoặc hết hạn") from exc
    if payload.get("typ") != "access" or not isinstance(payload.get("sub"), str):
        raise HTTPException(401, "Cần access token thiết bị")
    token_row = db.query(DeviceToken).filter(DeviceToken.token_hash == hash_secret(token), DeviceToken.token_type == "access", DeviceToken.revoked_at.is_(None)).first()
    device = db.query(Device).filter(Device.id == payload.get("sub"), Device.is_active.is_(True)).first()
    if not device or not token_row or token_row.device_id != device.id or _utc_naive(datetime.now(timezone.utc)) >= token_row.expires_at:
        raise HTTPException(401, "Token thiết bị đã bị thu hồi hoặc hết hạn")
    token_row.last_used_at = _utc_naive(datetime.now(timezone.utc))
    return device

@router.websocket("/ws/devices/{device_id}")
async def device_command_socket(websocket: WebSocket, device_id: str):
    # Agent connects with Authorization: Bearer <device access token>.
    token = websocket.headers.get("authorization", "")
    db = SessionLocal()
    try:
        if not token.lower().startswith("bearer "):
            await websocket.close(code=4401); return
        device = _device_from_access(db, token.split(" ", 1)[1])
        if device.id != device_id:
            await websocket.close(code=4403); return
        await websocket.accept()
        import asyncio
        while True:
            try:
                current_device = _device_from_access(db, token.split(" ", 1)[1])
                if current_device.id != device_id:
                    await websocket.close(code=4403)
                    return
            except HTTPException:
                await websocket.close(code=4401)
                return
            now = _utc_naive(datetime.now(timezone.utc))
            commands = db.query(DeviceCommand).filter(DeviceCommand.device_id == device.id, DeviceCommand.status == "pending", DeviceCommand.expires_at > now).order_by(DeviceCommand.created_at).all()
            for command in commands:
                command.status = "delivered"; command.delivered_at = now
                await websocket.send_json({"id": command.id, "command_type": command.command_type, "payload": command.payload, "expires_at": command.expires_at.isoformat()})
            if commands: db.commit()
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.01)
            except asyncio.TimeoutError:
                pass
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        return
    except HTTPException:
        try: await websocket.close(code=4401)
        except Exception: pass
    finally:
        db.close()

@router.post("/children/{child_id}/enrollments", response_model=EnrollmentCode, status_code=201)
def create_enrollment(child_id: str, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    child = db.query(Child).filter(Child.id == child_id, Child.parent_id == parent.id).first()
    if not child: raise HTTPException(404, "Không tìm thấy hồ sơ trẻ")
    code = f"{secrets.randbelow(100_000_000):08d}"
    expires = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.query(DeviceEnrollment).filter(DeviceEnrollment.child_id == child.id, DeviceEnrollment.status == "pending").update({"status": "revoked"}, synchronize_session=False)
    db.add(DeviceEnrollment(parent_id=parent.id, child_id=child.id, pairing_code_hash=hash_secret(code), status="pending", expires_at=_utc_naive(expires)))
    db.add(AuditLog(actor_user_id=parent.id, child_id=child.id, action="device_enrollment_code_created", new_values={"expires_at": expires.isoformat()}, ip_address=request.client.host if request.client else None))
    db.commit()
    return EnrollmentCode(code=code, expires_at=expires)

@router.post("/enroll", response_model=DeviceTokenPair, status_code=201)
def enroll_device(data: DeviceEnroll, db: Session = Depends(get_db)):
    now = _utc_naive(datetime.now(timezone.utc))
    enrollment = db.query(DeviceEnrollment).filter(DeviceEnrollment.pairing_code_hash == hash_secret(data.code), DeviceEnrollment.status == "pending", DeviceEnrollment.expires_at > now).with_for_update().first()
    if not enrollment: raise HTTPException(400, "Mã ghép đôi không hợp lệ hoặc đã hết hạn")
    existing = db.query(Device).filter(Device.device_fingerprint == hash_secret(data.device_fingerprint)).first()
    if existing: raise HTTPException(409, "Thiết bị này đã được đăng ký")
    claimed = db.query(DeviceEnrollment).filter(DeviceEnrollment.id == enrollment.id, DeviceEnrollment.status == "pending", DeviceEnrollment.expires_at > now).update({"status": "used", "used_at": now}, synchronize_session=False)
    if claimed != 1:
        db.rollback()
        raise HTTPException(409, "Mã ghép đôi vừa được sử dụng")
    device = Device(child_id=enrollment.child_id, name=data.device_name, device_fingerprint=hash_secret(data.device_fingerprint), os_version=data.os_version, is_active=True, policy_version=0)
    enrollment.device_fingerprint = hash_secret(data.device_fingerprint)
    db.add(device); db.flush()
    pair = _issue_pair(db, device)
    db.add(AuditLog(actor_user_id=enrollment.parent_id, child_id=enrollment.child_id, action="device_enrolled", new_values={"device_id": device.id, "device_name": device.name}, ip_address=None))
    db.commit()
    return pair

@router.post("/token/refresh", response_model=DeviceTokenPair)
def refresh_device_token(data: TokenRefresh, db: Session = Depends(get_db)):
    try:
        from app.core.security import decode_access_token
        payload = decode_access_token(data.refresh_token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Refresh token không hợp lệ") from exc
    if payload.get("typ") != "refresh": raise HTTPException(401, "Cần refresh token")
    row = db.query(DeviceToken).filter(DeviceToken.token_hash == hash_secret(data.refresh_token), DeviceToken.token_type == "refresh", DeviceToken.revoked_at.is_(None)).first()
    device = db.query(Device).filter(Device.id == payload.get("sub"), Device.is_active.is_(True)).first()
    if not row or not device or row.device_id != device.id or row.expires_at <= _utc_naive(datetime.now(timezone.utc)):
        raise HTTPException(401, "Refresh token đã bị thu hồi hoặc hết hạn")
    revoked_at = _utc_naive(datetime.now(timezone.utc))
    claimed = db.query(DeviceToken).filter(DeviceToken.id == row.id, DeviceToken.revoked_at.is_(None)).update({"revoked_at": revoked_at}, synchronize_session=False)
    if claimed != 1:
        db.rollback()
        raise HTTPException(401, "Refresh token đã được sử dụng")
    pair = _issue_pair(db, device); db.commit()
    return pair

@router.get("/mine", response_model=list[DeviceRead])
def list_devices(db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    return db.query(Device).join(Child).filter(Child.parent_id == parent.id).order_by(Device.created_at.desc()).all()

@router.delete("/{device_id}", status_code=204)
def revoke_device(device_id: str, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    device = db.query(Device).join(Child).filter(Device.id == device_id, Child.parent_id == parent.id).first()
    if not device: raise HTTPException(404, "Không tìm thấy thiết bị")
    device.is_active = False
    db.query(DeviceToken).filter(DeviceToken.device_id == device.id, DeviceToken.revoked_at.is_(None)).update({"revoked_at": _utc_naive(datetime.now(timezone.utc))}, synchronize_session=False)
    db.add(AuditLog(actor_user_id=parent.id, child_id=device.child_id, action="device_revoked", old_values={"is_active": True}, new_values={"is_active": False}, ip_address=request.client.host if request.client else None))
    db.commit()
    return None

@router.post("/heartbeat")
def heartbeat(data: HeartbeatIn, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu device bearer token")
    device = _device_from_access(db, authorization.split(" ", 1)[1])
    now = _utc_naive(datetime.now(timezone.utc))
    device.last_seen_at = now
    policy = get_effective_policy(db, child_id=device.child_id)
    signed_policy = None
    if policy:
        device.policy_version = policy.version
        canonical = policy_signature_payload(db, policy)
        # Sign the full wire object so a client can reject any modified field.
        signature = sign_policy(canonical)
        signed_policy = {**canonical, "id": policy.id, "signature": signature}
    commands = db.query(DeviceCommand).filter(DeviceCommand.device_id == device.id, DeviceCommand.status == "pending", DeviceCommand.expires_at > now).order_by(DeviceCommand.created_at).all()
    command_payloads = []
    for command in commands:
        command.status = "delivered"
        command.delivered_at = now
        command_payloads.append({"id": command.id, "command_type": command.command_type, "payload": command.payload, "status": command.status, "expires_at": command.expires_at})
    db.commit()
    return {"server_time": now.replace(tzinfo=timezone.utc), "policy_version": policy.version if policy else 0,
            "policy_changed": bool(policy and policy.version != data.policy_version),
            "policy": signed_policy if policy and policy.version != data.policy_version else None,
            "commands": command_payloads, "quota_used_sec": data.quota_used_sec, "is_locked": data.is_locked}

@router.post("/commands/{command_id}/result")
def command_result(command_id: str, data: CommandResult, authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu device bearer token")
    device = _device_from_access(db, authorization.split(" ", 1)[1])
    command = db.query(DeviceCommand).filter(DeviceCommand.id == command_id, DeviceCommand.device_id == device.id).first()
    if not command: raise HTTPException(404, "Không tìm thấy lệnh")
    if command.status not in {"pending", "delivered"}: raise HTTPException(409, "Lệnh đã được xử lý")
    if data.status not in {"executed", "failed"}: raise HTTPException(422, "Kết quả phải là executed hoặc failed")
    command.status = data.status
    command.executed_at = _utc_naive(datetime.now(timezone.utc))
    command.error_message = data.error_message
    db.commit()
    return {"id": command.id, "status": command.status}

@router.post("/mine/{device_id}/commands", status_code=201)
def create_command(device_id: str, data: CommandCreate, request: Request, db: Session = Depends(get_db), parent: User = Depends(get_current_parent)):
    command_type, idempotency_key = data.command_type, data.idempotency_key
    if command_type not in {"lock", "unlock", "add_time"}: raise HTTPException(422, "Loại lệnh không hợp lệ")
    if command_type == "add_time": payload = {"minutes": 15}
    else: payload = {}
    device = db.query(Device).join(Child).filter(Device.id == device_id, Child.parent_id == parent.id, Device.is_active.is_(True)).first()
    if not device: raise HTTPException(404, "Không tìm thấy thiết bị")
    prior = db.query(DeviceCommand).filter(DeviceCommand.device_id == device.id, DeviceCommand.idempotency_key == idempotency_key).first()
    if prior: return prior
    row = DeviceCommand(device_id=device.id, command_type=command_type, payload=payload, idempotency_key=idempotency_key, expires_at=_utc_naive(datetime.now(timezone.utc) + timedelta(minutes=5)))
    db.add(row); db.add(AuditLog(actor_user_id=parent.id, child_id=device.child_id, action="device_command_created", new_values={"command_type": command_type, "payload": payload, "device_id": device.id}, ip_address=request.client.host if request.client else None)); db.commit(); db.refresh(row)
    return row
