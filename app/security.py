# EN: Password hashing and login tokens.
# VI: Băm mật khẩu và tạo mã đăng nhập.
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .config import settings

COOKIE_NAME = "sakai_session"
ALGORITHM = "HS256"
hasher = PasswordHasher()
# EN: Checked when the email is unknown, so the response time does not reveal which emails are
# registered.
# Dùng khi email không tồn tại, để thời gian phản hồi không làm lộ email nào đã đăng ký.
DUMMY_HASH = hasher.hash("khong-phai-mat-khau-that")


def hash_password(password: str) -> str:
    return hasher.hash(password)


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
    expires = datetime.now(timezone.utc) + timedelta(hours=settings.session_hours)
    return jwt.encode({"sub": str(user_id), "exp": expires}, settings.secret_key, ALGORITHM)


# EN: Returns the user id, or None when the token is expired, forged or malformed.
# VI: Trả về mã người dùng, hoặc None nếu mã đăng nhập hết hạn, bị giả mạo hoặc sai định dạng.
def read_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
