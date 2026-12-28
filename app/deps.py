from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import COOKIE_NAME, read_token

Db = Annotated[Session, Depends(get_db)]


def optional_user(
    db: Db, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None
) -> User | None:
    user_id = read_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None
    return user if user and user.is_active else None


OptionalUser = Annotated[User | None, Depends(optional_user)]


def current_user(user: OptionalUser) -> User:
    if user is None:
        raise HTTPException(401, "Bạn cần đăng nhập")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def admin_user(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Bạn không có quyền quản trị")
    return user


AdminUser = Annotated[User, Depends(admin_user)]
