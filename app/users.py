# EN: Account lookups shared by the API and the command-line tools.
# VI: Tra cứu tài khoản, dùng chung cho API và các công cụ dòng lệnh.
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import User


# EN: Emails are stored in lower case, so the same address in capitals is the same account.
# VI: Email được lưu bằng chữ thường, nên cùng địa chỉ viết hoa vẫn là một tài khoản.
def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def email_exists(db: Session, email: str) -> bool:
    return find_user(db, email) is not None
