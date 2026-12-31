# EN: Registration, login, logout, session refresh and the current account.
# VI: Đăng ký, đăng nhập, đăng xuất, làm mới phiên và thông tin tài khoản hiện tại.
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from ..config import settings
from ..deps import CurrentUser, Db
from ..login_limit import clear_attempts, start_attempt
from ..models import RefreshToken, User
from ..schemas import ChangePasswordIn, LoginIn, RegisterIn, UserOut
from ..security import (
    COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    create_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from ..users import email_exists, find_user

router = APIRouter(prefix="/auth", tags=["Tài khoản"])


# EN: Issues both cookies and stores the refresh token hash. When old is given, it is
# revoked and linked to its replacement (rotation).
# VI: Cấp cả hai cookie và lưu mã băm refresh token. Nếu có old thì thu hồi old và nối
# nó tới token thay thế (xoay vòng).
def issue_session(response: Response, db: Db, user: User, old: RefreshToken | None = None) -> None:
    raw, hashed, expires = new_refresh_token()
    row = RefreshToken(user_id=user.id, token_hash=hashed, expires_at=expires)
    db.add(row)
    db.flush()
    if old is not None:
        old.revoked_at = datetime.now(timezone.utc)
        old.replaced_by_id = row.id
    db.commit()
    response.set_cookie(
        COOKIE_NAME,
        create_token(user.id),
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        raw,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/auth",
    )


def clear_session(response: Response) -> None:
    response.delete_cookie(
        COOKIE_NAME, httponly=True, secure=settings.cookie_secure, samesite="lax", path="/"
    )
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/auth",
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, response: Response, db: Db):
    if email_exists(db, data.email):
        raise HTTPException(409, "Email này đã được đăng ký")
    user = User(email=data.email, name=data.name, password_hash=hash_password(data.password))
    db.add(user)
    # EN: Two sign-ups at the same moment can both pass the check above. The unique column stops
    # the second one.
    # VI: Hai lần đăng ký cùng lúc có thể cùng qua bước kiểm tra trên. Cột email không cho trùng
    # sẽ chặn lần thứ hai.
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email này đã được đăng ký")
    issue_session(response, db, user)
    return user


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Db):
    start_attempt(db, data.email)
    user = find_user(db, data.email)
    if not verify_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Email hoặc mật khẩu không đúng")
    if not user.is_active:
        raise HTTPException(403, "Tài khoản đã bị khóa")
    clear_attempts(db, data.email)
    issue_session(response, db, user)
    return user


# EN: Tabs share one refresh cookie and may all send it when the session expires. A token that
# was just replaced is therefore still accepted for a few seconds, unless its session has been
# closed since by logging out or changing the password.
# VI: Các thẻ dùng chung một cookie refresh và có thể cùng gửi khi phiên hết hạn. Vì vậy token
# vừa được thay vẫn dùng được trong vài giây, trừ khi phiên đó đã bị đóng do đăng xuất hoặc
# đổi mật khẩu.
def just_replaced(db: Db, row: RefreshToken, now: datetime) -> bool:
    grace = timedelta(seconds=settings.refresh_reuse_grace_seconds)
    if row.replaced_by_id is None or now - row.revoked_at > grace:
        return False
    while row.replaced_by_id is not None:
        row = db.get(RefreshToken, row.replaced_by_id)
    return row.revoked_at is None


# EN: Exchanges the refresh cookie for a new pair of tokens. A revoked token presented
# again means it was copied, so every session of that user is revoked.
# VI: Đổi cookie refresh lấy cặp token mới. Token đã thu hồi mà bị trình lại nghĩa là nó
# đã bị sao chép, nên thu hồi mọi phiên của người dùng đó.
@router.post("/refresh", response_model=UserOut)
def refresh(
    response: Response,
    db: Db,
    raw: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
):
    if not raw:
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn")
    # EN: The row stays locked until commit, so requests with the same token take turns.
    # VI: Dòng này bị khóa đến khi commit, nên các yêu cầu cùng token phải lần lượt chờ nhau.
    row = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw))
        .with_for_update()
    )
    now = datetime.now(timezone.utc)
    if row is None:
        clear_session(response)
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn")
    reused = row.revoked_at is not None
    if reused and not just_replaced(db, row, now):
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == row.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        clear_session(response)
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn")
    user = db.get(User, row.user_id)
    if row.expires_at <= now or user is None or not user.is_active:
        row.revoked_at = now
        db.commit()
        clear_session(response)
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn")
    # EN: Leaves a replaced token unchanged, so using it again does not extend the grace period.
    # VI: Giữ nguyên token đã thay, nên dùng lại nó không kéo dài khoảng thời gian cho phép.
    issue_session(response, db, user, old=None if reused else row)
    return user

# EN: Changes the password, revokes every refresh token, then issues a fresh pair for
# this device. Other devices must log in again.
# VI: Đổi mật khẩu, thu hồi mọi refresh token, rồi cấp cặp token mới cho thiết bị này.
# Thiết bị khác phải đăng nhập lại.
@router.post("/change-password", status_code=204)
def change_password(data: ChangePasswordIn, response: Response, db: Db, user: CurrentUser):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(401, "Mật khẩu hiện tại không đúng")
    if data.new_password == data.current_password:
        raise HTTPException(400, "Mật khẩu mới phải khác mật khẩu hiện tại")
    user.password_hash = hash_password(data.new_password)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    issue_session(response, db, user)


@router.post("/logout", status_code=204)
def logout(
    response: Response,
    db: Db,
    raw: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
):
    if raw:
        row = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
        )
        if row is not None and row.revoked_at is None:
            row.revoked_at = datetime.now(timezone.utc)
            db.commit()
    clear_session(response)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user