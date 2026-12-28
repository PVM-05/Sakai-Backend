# EN: Command-line tool that creates an administrator. The website offers no way to become
# one.
# VI: Công cụ dòng lệnh tạo tài khoản quản trị. Website không có cách nào để tự lấy quyền này.
"""Tạo tài khoản quản trị: python -m app.create_admin email@cua-ban.com"""

import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from .database import SessionLocal
from .models import User
from .schemas import RegisterIn
from .security import hash_password


# EN: getpass hides the password while typing and keeps it out of the command history.
# VI: getpass ẩn mật khẩu khi gõ và không để lại trong lịch sử lệnh.
def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        sys.exit("Cách dùng: python -m app.create_admin email@cua-ban.com")
    try:
        data = RegisterIn(email=sys.argv[1], name="Quản trị", password=getpass("Mật khẩu: "))
    except ValidationError:
        sys.exit("Email không hợp lệ hoặc mật khẩu không đủ 8 ký tự.")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == data.email)):
            sys.exit("Email này đã được đăng ký.")
        db.add(
            User(
                email=data.email,
                name=data.name,
                password_hash=hash_password(data.password),
                is_admin=True,
            )
        )
        db.commit()
    print("Đã tạo tài khoản quản trị.")


if __name__ == "__main__":
    main()
