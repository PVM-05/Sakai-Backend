# EN: Shared dependencies. FastAPI runs them before an endpoint: optional_user, then
# current_user, then admin_user, each one stricter.
# VI: Các hàm phụ thuộc dùng chung. FastAPI chạy chúng trước endpoint: optional_user,
# current_user rồi admin_user, mức kiểm tra tăng dần.
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import COOKIE_NAME, read_token

Db = Annotated[Session, Depends(get_db)]


# EN: Reads the cookie and loads the account from the database, so locking a user takes effect
# at once.
# VI: Đọc cookie và nạp tài khoản từ cơ sở dữ liệu, nên khóa tài khoản có hiệu lực ngay.
def optional_user(
    db: Db, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None
) -> User | None:
    user_id = read_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None
    return user if user and user.is_active else None


OptionalUser = Annotated[User | None, Depends(optional_user)]


# EN: Stops with 401 when the visitor is not logged in.
# VI: Dừng với mã 401 nếu khách chưa đăng nhập.
def current_user(user: OptionalUser) -> User:
    if user is None:
        raise HTTPException(401, "Bạn cần đăng nhập")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


# EN: Stops with 403 when the account is not an administrator.
# VI: Dừng với mã 403 nếu tài khoản không phải quản trị viên.
def admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Bạn không có quyền quản trị")
    return user


AdminUser = Annotated[User, Depends(admin_user)]
