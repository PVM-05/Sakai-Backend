# EN: Feedback sent by users. Each user only sees their own messages.
# VI: Góp ý của người dùng. Mỗi người chỉ xem được góp ý của mình.
from fastapi import APIRouter
from sqlalchemy import select

from ..deps import CurrentUser, Db
from ..models import Feedback
from ..schemas import FeedbackIn, FeedbackOut

router = APIRouter(prefix="/feedback", tags=["Góp ý"])


@router.post("", response_model=FeedbackOut, status_code=201)
def send_feedback(data: FeedbackIn, db: Db, user: CurrentUser):
    item = Feedback(user_id=user.id, message=data.message)
    db.add(item)
    db.commit()
    return item


@router.get("", response_model=list[FeedbackOut])
def my_feedback(db: Db, user: CurrentUser):
    return db.scalars(
        select(Feedback).where(Feedback.user_id == user.id).order_by(Feedback.id.desc())
    ).all()
