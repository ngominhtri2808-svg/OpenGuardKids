import atexit
import base64
import os
import tempfile

_fd, TEST_DB = tempfile.mkstemp(prefix="openguardkids-tests-", suffix=".sqlite")
os.close(_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key-for-openguardkids-32-bytes"
os.environ["POLICY_SIGNING_KEY"] = "test-policy-signing-key-openguardkids-32-bytes"
os.environ["DATA_ENCRYPTION_KEY"] = base64.urlsafe_b64encode(b"0123456789abcdef0123456789abcdef").decode().rstrip("=")
os.environ["SESSION_COOKIE_SECURE"] = "false"

import pytest
from fastapi.testclient import TestClient

from app import models  # noqa: F401
from app.core.database import Base, engine
from app.main import app

atexit.register(lambda: os.path.exists(TEST_DB) and os.remove(TEST_DB))


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
