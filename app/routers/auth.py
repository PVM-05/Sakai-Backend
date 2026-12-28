# EN: Registration, login, logout and the current account.
# VI: Đăng ký, đăng nhập, đăng xuất và thông tin tài khoản hiện tại.
from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..config import settings
from ..deps import CurrentUser, Db
from ..models import User
from ..schemas import LoginIn, RegisterIn, UserOut
from ..security import COOKIE_NAME, create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Tài khoản"])


# EN: HttpOnly keeps JavaScript from reading the cookie; SameSite=Lax stops other sites from
# sending requests with it.
# VI: HttpOnly không cho JavaScript đọc cookie, SameSite=Lax ngăn website khác gửi yêu cầu kèm
# cookie này.
def set_session(response: Response, user: User) -> None:
    response.set_cookie(
        COOKIE_NAME,
        create_token(user.id),
        max_age=settings.session_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


# EN: The unique column decides whether the email is taken. Checking first would let two
# simultaneous requests both pass.
# VI: Cột duy nhất quyết định email đã dùng hay chưa. Nếu kiểm tra trước thì hai yêu cầu cùng
# lúc có thể cùng lọt qua.
@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, response: Response, db: Db):
    user = User(email=data.email, name=data.name, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email này đã được đăng ký")
    set_session(response, user)
    return user


# EN: The same message is used for a wrong email and a wrong password, so attackers learn
# nothing.
# VI: Sai email và sai mật khẩu dùng chung một thông báo để người dò mật khẩu không có thêm
# thông tin.
@router.post("/login", response_model=UserOut)
def login(data: LoginIn, response: Response, db: Db):
    user = db.scalar(select(User).where(User.email == data.email))
    if not verify_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Email hoặc mật khẩu không đúng")
    if not user.is_active:
        raise HTTPException(403, "Tài khoản đã bị khóa")
    set_session(response, user)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response):
    response.delete_cookie(
        COOKIE_NAME, httponly=True, secure=settings.cookie_secure, samesite="lax"
    )


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
