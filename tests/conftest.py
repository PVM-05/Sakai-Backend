# EN: Shared test setup. Tests run in their own PostgreSQL database, named like the one in
# DATABASE_URL plus "_test", and it is emptied before every test. The real data is never used.
# VI: Phần chuẩn bị chung cho kiểm thử. Kiểm thử chạy trong cơ sở dữ liệu PostgreSQL riêng, tên
# là tên trong DATABASE_URL thêm "_test", và được làm trống trước mỗi bài. Dữ liệu thật không
# bao giờ được dùng tới.
import os

os.environ["SECRET_KEY"] = "khoa-chi-dung-khi-kiem-thu-0123456789"
os.environ["COOKIE_SECURE"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker

from app.config import settings

# EN: Must run before app.database is imported, because the engine is created there.
# VI: Phải chạy trước khi nạp app.database, vì kết nối được tạo ở đó.
main_url = make_url(settings.database_url)
test_url = main_url.set(database=f"{main_url.database}_test")
settings.database_url = test_url.render_as_string(hide_password=False)

from app.database import Base, get_db
from app.main import app
from app.models import User
from app.security import hash_password

PASSWORD = "mat-khau-thu-nghiem"


# EN: Creates the test database on the first run, then rebuilds its tables from the models.
# VI: Tạo cơ sở dữ liệu kiểm thử ở lần chạy đầu, rồi dựng lại các bảng theo models.
@pytest.fixture(scope="session")
def engine():
    server = create_engine(main_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        query = text("SELECT 1 FROM pg_database WHERE datname = :name")
        if not connection.scalar(query, {"name": test_url.database}):
            name = connection.dialect.identifier_preparer.quote(test_url.database)
            connection.execute(text(f"CREATE DATABASE {name}"))
    server.dispose()
    engine = create_engine(test_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    with sessionmaker(engine, expire_on_commit=False)() as session:
        yield session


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
