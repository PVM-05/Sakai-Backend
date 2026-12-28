# EN: Shared test setup. Each test gets an empty in-memory database, so tests never affect
# each other or the real data.
# VI: Phần chuẩn bị chung cho kiểm thử. Mỗi bài dùng một cơ sở dữ liệu trống trong bộ nhớ, nên
# không ảnh hưởng nhau hay dữ liệu thật.
import os

os.environ["SECRET_KEY"] = "khoa-chi-dung-khi-kiem-thu-0123456789"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["COOKIE_SECURE"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import User
from app.security import hash_password

PASSWORD = "mat-khau-thu-nghiem"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


# EN: Replaces the real database with the test one. Each client keeps its own cookies, like a
# separate browser.
# VI: Thay cơ sở dữ liệu thật bằng bản kiểm thử. Mỗi client giữ cookie riêng, giống một trình
# duyệt riêng.
@pytest.fixture
def make_client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield lambda: TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def user_client(make_client):
    client = make_client()
    data = {"email": "khach@example.com", "name": "Khách", "password": PASSWORD}
    assert client.post("/api/auth/register", json=data).status_code == 201
    return client


@pytest.fixture
def admin_client(make_client, db):
    db.add(
        User(
            email="admin@example.com",
            name="Quản trị",
            password_hash=hash_password(PASSWORD),
            is_admin=True,
        )
    )
    db.commit()
    client = make_client()
    data = {"email": "admin@example.com", "password": PASSWORD}
    assert client.post("/api/auth/login", json=data).status_code == 200
    return client
