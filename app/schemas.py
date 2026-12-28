from datetime import datetime, timezone
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    HttpUrl,
    StringConstraints,
    TypeAdapter,
)


def as_utc(value: datetime) -> datetime:
    """SQLite không lưu múi giờ, nên gắn lại UTC khi trả về."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def https_only(value: str) -> str:
    url = TypeAdapter(HttpUrl).validate_python(value)
    if url.scheme != "https":
        raise ValueError("Liên kết phải dùng https")
    return str(url)


UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
Email = Annotated[EmailStr, AfterValidator(str.lower)]
HttpsUrl = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2000), AfterValidator(https_only)
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Version = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Slug = Annotated[
    str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", min_length=1, max_length=100)
]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
# Ảnh nằm trong thư mục public của frontend, ví dụ /xoa-phu-de.webp
ImagePath = Annotated[
    str, StringConstraints(pattern=r"^(/[A-Za-z0-9_-][A-Za-z0-9._-]*)+$", max_length=300)
]
Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    email: Email
    name: Name
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=128)


class UserOut(Output):
    id: int
    email: str
    name: str
    is_admin: bool
    is_active: bool
    created_at: UtcDatetime


class UserUpdate(BaseModel):
    is_active: bool


class ProductIn(BaseModel):
    slug: Slug
    name: Name
    summary: Summary
    description: str = Field(default="", max_length=20000)
    image_path: ImagePath | None = None
    is_published: bool = False


class ReleaseIn(BaseModel):
    product_id: int
    version: Version
    notes: str = Field(default="", max_length=20000)
    download_url: HttpsUrl
    is_published: bool = False


class ReleaseOut(Output):
    id: int
    version: str
    notes: str
    created_at: UtcDatetime


class ProductOut(Output):
    id: int
    slug: str
    name: str
    summary: str
    image_path: str | None


class ProductDetailOut(ProductOut):
    description: str
    releases: list[ReleaseOut] = []


class AdminProductOut(ProductOut):
    description: str
    is_published: bool


class AdminReleaseOut(ReleaseOut):
    product_id: int
    download_url: str
    is_published: bool
    download_count: int = 0


class FeedbackIn(BaseModel):
    message: Message


class FeedbackUpdate(BaseModel):
    is_resolved: bool


class FeedbackOut(Output):
    id: int
    message: str
    is_resolved: bool
    created_at: UtcDatetime


class AdminFeedbackOut(FeedbackOut):
    user: UserOut
