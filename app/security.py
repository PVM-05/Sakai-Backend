# EN: Password hashing and login tokens.
# VI: Băm mật khẩu và tạo mã đăng nhập.
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .config import settings

COOKIE_NAME = "sakai_session"
REFRESH_COOKIE_NAME = "sakai_refresh"
ALGORITHM = "HS256"

hasher = PasswordHasher()



def hash_password(password: str) -> str:
    return hasher.hash(password)

DUMMY_HASH = hasher.hash("khong-phai-mat-khau-that")


# EN: Always runs one hash check, even without an account, to keep the response time similar.
# VI: Luôn chạy một lần kiểm tra mã băm, kể cả khi không có tài khoản, để thời gian phản hồi
# gần như nhau.
def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        hasher.verify(password_hash or DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


# EN: Creates a signed JWT holding the user id and the expiry time. The content is signed, not
# encrypted, so it holds no secrets.
# VI: Tạo JWT có chữ ký, chứa mã người dùng và thời hạn. Nội dung chỉ được ký, không mã hóa,
# nên không chứa bí mật.
def create_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": str(user_id), "type": "access", "iat": now, "exp": expires, "jti": uuid.uuid4().hex},
        settings.secret_key,
        ALGORITHM,
    )


# EN: Returns the user id, or None when the token is expired, forged or malformed.
# VI: Trả về mã người dùng, hoặc None nếu mã đăng nhập hết hạn, bị giả mạo hoặc sai định dạng.
def read_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "type"]},
        )
        if payload["type"] != "access":
            return None
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None

# EN: A refresh token is a long random string, not a JWT. Only its SHA-256 hash goes to
# the database; the raw value goes to the browser cookie and is never stored.
# VI: Refresh token là chuỗi ngẫu nhiên dài, không phải JWT. Chỉ bản băm SHA-256 vào cơ
# sở dữ liệu; giá trị gốc vào cookie trình duyệt và không lưu ở đâu khác.
def hash_refresh_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str, datetime]:
    raw = secrets.token_urlsafe(48)
    expires = datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_expire_days)
    return raw, hash_refresh_token(raw), expires    
