# EN: Slows down password guessing. Failed logins are counted per email in the database, so the
# limit also holds across several server processes and restarts.
# VI: Làm chậm việc dò mật khẩu. Số lần đăng nhập sai được đếm theo email trong cơ sở dữ liệu, nên
# giới hạn vẫn đúng khi chạy nhiều tiến trình hoặc khởi động lại máy chủ.
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import LoginAttempt

MAX_ATTEMPTS = 5
WINDOW = timedelta(minutes=5)


# EN: Records an attempt before the password is checked, or stops with 429. Unknown emails are
# counted too, so the answer does not reveal which accounts exist.
# VI: Ghi một lần thử trước khi kiểm tra mật khẩu, hoặc dừng với mã 429. Email không tồn tại cũng
# được đếm, nên câu trả lời không để lộ tài khoản nào có thật.
def start_attempt(db: Session, email: str) -> None:
    now = datetime.now(timezone.utc)
    # EN: Attempts for one email take turns, so sending many at once does not pass the limit.
    # VI: Các lần thử cùng email phải lần lượt chờ nhau, nên gửi nhiều lần cùng lúc cũng không
    # vượt được giới hạn.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(email, 0))))
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at <= now - WINDOW))
    count, oldest = db.execute(
        select(func.count(), func.min(LoginAttempt.created_at)).where(LoginAttempt.email == email)
    ).one()
    blocked = count >= MAX_ATTEMPTS
    if not blocked:
        db.add(LoginAttempt(email=email, created_at=now))
    db.commit()
    if blocked:
        seconds = max(1, int((oldest + WINDOW - now).total_seconds()))
        minutes = -(-seconds // 60)
        raise HTTPException(
            429,
            f"Bạn đã thử đăng nhập quá nhiều lần. Hãy thử lại sau {minutes} phút.",
            headers={"Retry-After": str(seconds)},
        )


# EN: Called after a correct password. The caller commits.
# VI: Gọi khi mật khẩu đúng. Nơi gọi sẽ commit.
def clear_attempts(db: Session, email: str) -> None:
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
