# EN: Database connection. SQLite is used for development; changing DATABASE_URL switches to
# PostgreSQL.
# VI: Kết nối cơ sở dữ liệu. Khi phát triển dùng SQLite, đổi DATABASE_URL để chuyển sang
# PostgreSQL.
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if is_sqlite else {},
)

if is_sqlite:

    # EN: SQLite ignores foreign keys by default, so they are switched on for every new
    # connection.
    # VI: SQLite mặc định bỏ qua khóa ngoại, nên phải bật cho từng kết nối mới.
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")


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
