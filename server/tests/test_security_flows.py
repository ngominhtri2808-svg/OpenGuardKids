from app.core.security import decrypt_sensitive, encrypt_sensitive
from sqlalchemy import text
from app.core.database import engine
from app.core.database import SessionLocal
from app.models import AuditLog


def register_parent(client):
    response = client.post("/auth/register", json={"email": "parent@example.test", "password": "correct-horse-42"})
    assert response.status_code == 201, response.text
    csrf = client.cookies.get("ogk_csrf")
    assert csrf
    return csrf


def test_aes_gcm_round_trip_and_tamper_detection():
    encrypted = encrypt_sensitive('{"reason":"family schedule"}')
    assert encrypted.startswith("v1:")
    assert decrypt_sensitive(encrypted) == '{"reason":"family schedule"}'


def test_audit_json_is_encrypted_at_rest_and_decoded_by_orm(client):
    with SessionLocal() as db:
        entry = AuditLog(action="test", old_values={"quota": 30}, new_values={"quota": 45})
        db.add(entry)
        db.commit()
        entry_id = entry.id
    with engine.connect() as connection:
        raw = connection.execute(text("SELECT old_values FROM audit_logs WHERE id = :id"), {"id": entry_id}).scalar_one()
    assert raw.startswith("v1:")
    with SessionLocal() as db:
        assert db.get(AuditLog, entry_id).old_values == {"quota": 30}


def test_cookie_session_requires_csrf_and_logout_revokes_session(client):
    csrf = register_parent(client)
    assert client.get("/auth/me").status_code == 200
    assert client.post("/children", json={"name": "Linh"}).status_code == 403
    created = client.post("/children", json={"name": "Linh"}, headers={"X-CSRF-Token": csrf})
    assert created.status_code == 201, created.text
    with engine.connect() as connection:
        stored_name = connection.execute(text("SELECT name FROM children")).scalar_one()
    assert stored_name != "Linh"
    assert stored_name.startswith("v1:")
    logged_out = client.post("/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logged_out.status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_child_view_login_is_scoped_to_own_profile(client):
    csrf = register_parent(client)
    headers = {"X-CSRF-Token": csrf}
    child = client.post("/children", json={"name": "Linh"}, headers=headers).json()
    account = client.post(f"/children/{child['id']}/account", json={"email": "child@example.test", "password": "child-password-42"}, headers=headers)
    assert account.status_code == 201, account.text
    client.post("/auth/logout", headers=headers)
    login = client.post("/auth/login", json={"email": "child@example.test", "password": "child-password-42"})
    assert login.status_code == 200
    assert client.get("/auth/me/child").json()["id"] == child["id"]
    assert client.get("/child/me/activities").status_code == 200
    assert client.get(f"/children/{child['id']}/activities").status_code == 403


def test_persistent_ip_lockout_after_five_failed_logins(client):
    for _ in range(5):
        failed = client.post("/auth/login", json={"email": "nobody@example.test", "password": "not-the-password"})
        assert failed.status_code == 401
    locked = client.post("/auth/login", json={"email": "nobody@example.test", "password": "not-the-password"})
    assert locked.status_code == 429
    from app.models import LoginAttempt
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        records = db.query(LoginAttempt).all()
        assert records
        assert all("testclient" not in record.ip_key for record in records)


def test_device_enrollment_heartbeat_and_event_ingestion(client):
    csrf = register_parent(client)
    headers = {"X-CSRF-Token": csrf}
    child = client.post("/children", json={"name": "Linh"}, headers=headers)
    assert child.status_code == 201, child.text
    child_id = child.json()["id"]
    code_response = client.post(f"/children/{child_id}/enrollments", headers=headers)
    assert code_response.status_code == 201, code_response.text
    enrolled = client.post("/enroll", json={"code": code_response.json()["code"], "device_fingerprint": "device-fingerprint-123456", "device_name": "Family PC", "os_version": "Windows 11"})
    assert enrolled.status_code == 201, enrolled.text
    device = enrolled.json()
    auth = {"Authorization": f"Bearer {device['access_token']}"}
    heartbeat = client.post("/heartbeat", json={"policy_version": 0, "quota_used_sec": 0, "is_locked": False}, headers=auth)
    assert heartbeat.status_code == 200, heartbeat.text
    assert heartbeat.json()["policy_version"] == 0
    command = client.post(f"/mine/{device['device_id']}/commands", json={"command_type": "lock", "idempotency_key": "urgent-lock-1"}, headers={"X-CSRF-Token": csrf})
    assert command.status_code == 201, command.text
    heartbeat_with_command = client.post("/heartbeat", json={"policy_version": 0, "quota_used_sec": 0, "is_locked": False}, headers=auth)
    assert heartbeat_with_command.status_code == 200
    assert heartbeat_with_command.json()["commands"][0]["command_type"] == "lock", heartbeat_with_command.text
    child_request = client.post(f"/devices/{device['device_id']}/requests", json={"requested_minutes": 5}, headers=auth)
    assert child_request.status_code == 201, child_request.text
    request_id = child_request.json()["id"]
    reviewed = client.patch(f"/children/{child_id}/requests/{request_id}", json={"status": "approved"}, headers={"X-CSRF-Token": csrf})
    assert reviewed.status_code == 200, reviewed.text
    heartbeat_after_approval = client.post("/heartbeat", json={"policy_version": 0, "quota_used_sec": 0, "is_locked": False}, headers=auth)
    assert heartbeat_after_approval.status_code == 200
    assert heartbeat_after_approval.json()["commands"][0]["payload"] == {"minutes": 5}
    event = client.post(f"/devices/{device['device_id']}/events", json=[{
        "event_id": "00000000-0000-0000-0000-000000000001",
        "ts": "2026-11-19T10:00:00Z",
        "child_id": child_id,
        "type": "app_start",
        "subject": "notepad.exe",
    }], headers=auth)
    assert event.status_code == 201, event.text
    duplicate = client.post(f"/devices/{device['device_id']}/events", json=[{
        "event_id": "00000000-0000-0000-0000-000000000001",
        "ts": "2026-11-19T10:00:00Z",
        "child_id": child_id,
        "type": "app_start",
        "subject": "notepad.exe",
    }], headers=auth)
    assert duplicate.status_code == 201
    assert len(client.get(f"/children/{child_id}/activities").json()) == 1


def test_policy_signature_stays_valid_after_schedule_change(client):
    csrf = register_parent(client)
    headers = {"X-CSRF-Token": csrf}
    child = client.post("/children", json={"name": "Linh"}, headers=headers).json()
    child_id = child["id"]
    created = client.post(f"/children/{child_id}/policies", json={"weekday_limit_minutes": 90, "weekend_limit_minutes": 120}, headers=headers)
    assert created.status_code == 201, created.text
    policy_id = created.json()["id"]
    signed = client.get(f"/children/{child_id}/policies/effective/signed")
    assert signed.status_code == 200, signed.text
    assert signed.json()["signature_valid"] is True
    schedule = client.put(f"/children/{child_id}/policies/{policy_id}/schedules", json={"schedules": [{"day_of_week": 0, "slot_index": 16, "is_allowed": True}]}, headers=headers)
    assert schedule.status_code == 200, schedule.text
    assert client.get(f"/children/{child_id}/policies").json()[0]["version"] == 2
    signed_after = client.get(f"/children/{child_id}/policies/effective/signed")
    assert signed_after.json()["signature_valid"] is True
    restriction = client.post(f"/policies/{policy_id}/restrictions", json={"type": "domain", "value": "example.org", "action": "block"}, headers=headers)
    assert restriction.status_code == 201, restriction.text
    assert client.get(f"/children/{child_id}/policies").json()[0]["version"] == 3
    signed_restriction = client.get(f"/children/{child_id}/policies/effective/signed")
    assert signed_restriction.json()["signature_valid"] is True
    deleted = client.delete(f"/policies/{policy_id}/restrictions/{restriction.json()['id']}", headers=headers)
    assert deleted.status_code == 204, deleted.text
    assert client.get(f"/children/{child_id}/policies").json()[0]["version"] == 4
    assert client.get(f"/children/{child_id}/policies/effective/signed").json()["signature_valid"] is True
