# EN: Shapes of the data that enters and leaves the API. Pydantic validates every request
# before our code runs. Names ending in In are inputs, names ending in Out are outputs.
# VI: Hình dạng dữ liệu vào và ra của API. Pydantic kiểm tra mọi yêu cầu trước khi mã xử lý
# chạy. Tên kết thúc bằng In là đầu vào, bằng Out là đầu ra.
from datetime import datetime, timezone
from typing import Annotated, Literal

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


# EN: PostgreSQL returns times in the zone of its connection, so they are converted to UTC.
def as_utc(value: datetime) -> datetime:
    """PostgreSQL trả giờ theo múi giờ của kết nối, nên đổi về UTC khi trả ra."""
    return value.astimezone(timezone.utc)


# EN: Only https links are accepted, which blocks javascript: links and unencrypted downloads.
# VI: Chỉ nhận liên kết https, nhờ đó chặn được liên kết javascript: và tải tệp không mã hóa.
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


# EN: There is no is_admin field here, so nobody can register themselves as an administrator.
# VI: Lớp này không có trường is_admin, nên không ai tự đăng ký được quyền quản trị.
class RegisterIn(BaseModel):
    email: Email
    name: Name
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: Email
    password: str = Field(max_length=128)

class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)    


# EN: Lists the fields that may be returned. The password hash is left out on purpose.
# VI: Liệt kê các trường được phép trả về. Mã băm mật khẩu được cố ý bỏ ra ngoài.
class UserOut(Output):
    id: int
    email: str
    name: str
    is_admin: bool
    is_active: bool
    created_at: UtcDatetime


class UserUpdate(BaseModel):
    is_active: bool


def check_suffix(extensions: tuple[str, ...]):
    def validate(path: str) -> str:
        if not path.lower().endswith(extensions):
            raise ValueError("Định dạng tệp không hợp lệ")
        return path
    return AfterValidator(validate)


Picture = Annotated[ImagePath, check_suffix((".png", ".jpg", ".jpeg", ".webp", ".avif"))]
Movie = Annotated[ImagePath, check_suffix((".mp4", ".webm"))]


class PictureItem(BaseModel):
    kind: Literal["image"]
    title: Name
    src: Picture


class VideoItem(BaseModel):
    kind: Literal["video"]
    title: Name
    src: Movie
    poster: Picture
    note: str = Field(default="", max_length=300)
    simulated: bool = True


MediaItem = Annotated[PictureItem | VideoItem, Field(discriminator="kind")]


class Showcase(BaseModel):
    features: list[Summary] = Field(default_factory=list, max_length=12)
    needs: list[Summary] = Field(default_factory=list, max_length=12)
    media: list[MediaItem] = Field(default_factory=list, max_length=8)
    guide: str = Field(default="", max_length=5000)


class ProductIn(BaseModel):
    showcase: Showcase = Field(default_factory=Showcase)
    category: Literal["tool","skill"] = "tool"
    price: int = Field(default=0, ge=0, le=2_000_000_000, strict=True)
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
    showcase: Showcase
    id: int
    price: int
    category: str
    slug: str
    name: str
    summary: str
    image_path: str | None
    # EN: Newest published version. Empty when there is nothing to download yet.
    # VI: Phiên bản đang hiện mới nhất. Để trống khi chưa có gì để tải.
    latest: ReleaseOut | None


class ProductDetailOut(ProductOut):
    description: str
    releases: list[ReleaseOut]


class AdminProductOut(ProductOut):
    description: str
    is_published: bool


# EN: Administrators also see the original link and the download count.
# VI: Quản trị viên xem thêm được liên kết gốc và số lượt tải.
class AdminReleaseOut(ReleaseOut):
    product_id: int
    download_url: str
    is_published: bool
    download_count: int = 0


class FeedbackIn(BaseModel):
    message: Message


# EN: Sends a reply, changes the status, or both.
# VI: Gửi câu trả lời, đổi trạng thái, hoặc cả hai.
class FeedbackUpdate(BaseModel):
    is_resolved: bool | None = None
    reply: Message | None = None


class FeedbackOut(Output):
    id: int
    message: str
    reply: str | None
    replied_at: UtcDatetime | None
    is_resolved: bool
    created_at: UtcDatetime


class AdminFeedbackOut(FeedbackOut):
    user: UserOut
