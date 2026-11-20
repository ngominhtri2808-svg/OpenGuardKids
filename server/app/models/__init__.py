"""Import all ORM models so SQLAlchemy can resolve string relationships."""

from app.models.activity import Activity
from app.models.audit_log import AuditLog
from app.models.child import Child
from app.models.child_request import ChildRequest
from app.models.device import Device
from app.models.device_command import DeviceCommand
from app.models.device_enrollment import DeviceEnrollment
from app.models.device_token import DeviceToken
from app.models.policy import Policy
from app.models.policy_schedule import PolicySchedule
from app.models.restriction import Restriction
from app.models.user import User
from app.models.user_session import UserSession
from app.models.login_attempt import LoginAttempt

__all__ = [
    "Activity",
    "AuditLog",
    "Child",
    "ChildRequest",
    "Device",
    "DeviceCommand",
    "DeviceEnrollment",
    "DeviceToken",
    "Policy",
    "PolicySchedule",
    "Restriction",
    "User",
    "UserSession",
    "LoginAttempt",
]
