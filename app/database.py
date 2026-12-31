# EN: Connection to PostgreSQL. The address comes from DATABASE_URL.
# VI: Kết nối PostgreSQL. Địa chỉ lấy từ DATABASE_URL.
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

# EN: pool_pre_ping replaces connections that PostgreSQL closed, for example after a restart.
# VI: pool_pre_ping thay kết nối đã bị PostgreSQL đóng, ví dụ sau khi khởi động lại.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


# EN: Parent class of all tables. Alembic reads its metadata to generate migrations.
# VI: Lớp cha của mọi bảng. Alembic đọc thông tin từ lớp này để sinh bước chuyển đổi dữ liệu.
class Base(DeclarativeBase):
    pass


# EN: Dependency: one database session per request, closed automatically when the request
# ends.
# VI: Hàm phụ thuộc: mỗi yêu cầu dùng một phiên cơ sở dữ liệu, tự đóng khi xử lý xong.
def get_db():
    with SessionLocal() as db:
        yield db
