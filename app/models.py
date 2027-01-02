# EN: Database tables, written as SQLAlchemy classes. Relations: Product 1-n Release 1-n
# Download, User 1-n Download, User 1-n Feedback.
# VI: Các bảng dữ liệu viết dưới dạng lớp SQLAlchemy. Quan hệ: Product 1-n Release 1-n
# Download, User 1-n Download, User 1-n Feedback.
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


# EN: An account. Only the Argon2 hash is stored, never the password itself.
# VI: Tài khoản người dùng. Chỉ lưu mã băm Argon2, không lưu mật khẩu gốc.
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# EN: A product shown on the website. The slug is the readable part of its URL, for example
# /san-pham/sakai-studio.
# VI: Sản phẩm hiển thị trên website. Slug là phần dễ đọc trong địa chỉ, ví dụ
# /san-pham/sakai-studio.
class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    showcase: Mapped[dict] = mapped_column(JSON, default=dict)
    category: Mapped[str] = mapped_column(String(12), default="tool")
    price: Mapped[int] = mapped_column(default=0)
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    summary: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    image_path: Mapped[str | None] = mapped_column(String(300))
    is_published: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    # EN: Published versions only, newest first.
    # VI: Chỉ gồm các phiên bản đang hiện, bản mới nhất đứng trước.
    releases: Mapped[list["Release"]] = relationship(
        primaryjoin="and_(Release.product_id == Product.id, Release.is_published)",
        order_by="(Release.created_at.desc(), Release.id.desc())",
        lazy="selectin",
        viewonly=True,
    )

    @property
    def latest(self) -> "Release | None":
        return self.releases[0] if self.releases else None


# EN: One version of a product. Two products may both have version 1.0.0, but one product
# cannot have it twice.
# VI: Một phiên bản của sản phẩm. Hai sản phẩm có thể cùng có bản 1.0.0, nhưng một sản phẩm
# không được trùng phiên bản.
class Release(Base):
    __tablename__ = "releases"
    __table_args__ = (UniqueConstraint("product_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    version: Mapped[str] = mapped_column(String(50))
    notes: Mapped[str] = mapped_column(Text, default="")
    download_url: Mapped[str] = mapped_column(String(2000))
    is_published: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    product: Mapped[Product] = relationship()


# EN: One row per click on a download link. The user is empty for visitors who are not logged
# in.
# VI: Mỗi lần bấm liên kết tải tạo một dòng. Khách chưa đăng nhập thì để trống người dùng.
class Download(Base):
    __tablename__ = "downloads"

    id: Mapped[int] = mapped_column(primary_key=True)
    release_id: Mapped[int] = mapped_column(ForeignKey("releases.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# EN: A suggestion or bug report sent by a logged-in user.
# VI: Góp ý hoặc báo lỗi do người dùng đã đăng nhập gửi.
class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    message: Mapped[str] = mapped_column(Text)
    reply: Mapped[str | None] = mapped_column(Text)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_resolved: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user: Mapped[User] = relationship()

class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "product_id", "active"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    active: Mapped[bool | None] = mapped_column(default=True)
    price: Mapped[int]
    status: Mapped[str] = mapped_column(String(12), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user: Mapped[User] = relationship()
    product: Mapped[Product] = relationship()


# EN: A recent login attempt. Rows are deleted after a correct password or a few minutes.
# VI: Một lần thử đăng nhập gần đây. Dòng bị xóa khi mật khẩu đúng hoặc sau vài phút.
class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by_id: Mapped[int | None] = mapped_column(ForeignKey("refresh_tokens.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user: Mapped[User] = relationship()
