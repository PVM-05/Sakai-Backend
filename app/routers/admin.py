# EN: Administration endpoints. The router itself requires an administrator, so a new endpoint
# added here is protected by default.
# VI: Các endpoint quản trị. Cả nhóm yêu cầu quyền quản trị, nên endpoint mới thêm vào đây
# được bảo vệ sẵn.
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from ..deps import AdminUser, Db, admin_user
from ..models import Download, Feedback, Product, Release, User
from ..schemas import (
    AdminFeedbackOut,
    AdminProductOut,
    AdminReleaseOut,
    FeedbackUpdate,
    ProductIn,
    ReleaseIn,
    UserOut,
    UserUpdate,
)

router = APIRouter(prefix="/admin", tags=["Quản trị"], dependencies=[Depends(admin_user)])


# EN: Loads a row by id or stops with 404.
# VI: Nạp một dòng theo mã, không có thì dừng với mã 404.
def find(db, model, item_id: int):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Không tìm thấy dữ liệu")
    return item


# EN: Saves a row. A duplicate value cancels the transaction and becomes a readable 409 error.
# VI: Lưu một dòng. Giá trị trùng sẽ hủy giao dịch và trả về lỗi 409 dễ hiểu.
def save(db, item, conflict: str) -> None:
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, conflict)


# EN: Adds the download count, which is computed from the downloads table and not stored.
# VI: Thêm số lượt tải, được đếm từ bảng downloads chứ không lưu sẵn.
def release_output(db, release: Release) -> AdminReleaseOut:
    result = AdminReleaseOut.model_validate(release)
    result.download_count = db.scalar(
        select(func.count()).select_from(Download).where(Download.release_id == release.id)
    )
    return result


def save_release(db, release: Release, data: ReleaseIn) -> AdminReleaseOut:
    find(db, Product, data.product_id)
    for field, value in data.model_dump().items():
        setattr(release, field, value)
    save(db, release, "Sản phẩm đã có phiên bản này")
    return release_output(db, release)


def save_product(db, product: Product, data: ProductIn) -> Product:
    for field, value in data.model_dump().items():
        # Older clients may omit store fields when editing an existing product.
        if field in {"price", "category", "showcase"} and field not in data.model_fields_set:
            continue
        setattr(product, field, value)
    save(db, product, "Đường dẫn này đã được dùng cho sản phẩm khác")
    return product


@router.get("/products", response_model=list[AdminProductOut])
def list_products(db: Db):
    return db.scalars(select(Product).order_by(Product.id)).all()


@router.post("/products", response_model=AdminProductOut, status_code=201)
def create_product(data: ProductIn, db: Db):
    return save_product(db, Product(), data)


@router.put("/products/{product_id}", response_model=AdminProductOut)
def update_product(product_id: int, data: ProductIn, db: Db):
    return save_product(db, find(db, Product, product_id), data)


@router.get("/releases", response_model=list[AdminReleaseOut])
def list_releases(db: Db):
    releases = db.scalars(select(Release).order_by(Release.created_at.desc())).all()
    return [release_output(db, release) for release in releases]


@router.post("/releases", response_model=AdminReleaseOut, status_code=201)
def create_release(data: ReleaseIn, db: Db):
    return save_release(db, Release(), data)


@router.put("/releases/{release_id}", response_model=AdminReleaseOut)
def update_release(release_id: int, data: ReleaseIn, db: Db):
    return save_release(db, find(db, Release, release_id), data)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Db):
    return db.scalars(select(User).order_by(User.id.desc())).all()


# EN: Locks or unlocks an account. Administrators cannot lock themselves out.
# VI: Khóa hoặc mở khóa tài khoản. Quản trị viên không thể tự khóa mình.
@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, db: Db, admin: AdminUser):
    if user_id == admin.id:
        raise HTTPException(400, "Bạn không thể khóa chính mình")
    user = find(db, User, user_id)
    user.is_active = data.is_active
    db.commit()
    return user


@router.get("/feedback", response_model=list[AdminFeedbackOut])
def list_feedback(db: Db):
    return db.scalars(
        select(Feedback).options(joinedload(Feedback.user)).order_by(Feedback.id.desc())
    ).all()


# EN: Replying also marks the feedback as resolved. Sending another reply replaces the old one.
# VI: Trả lời xong thì góp ý được coi là đã xử lý. Gửi lần nữa sẽ thay câu trả lời cũ.
@router.patch("/feedback/{feedback_id}", response_model=AdminFeedbackOut)
def update_feedback(feedback_id: int, data: FeedbackUpdate, db: Db):
    item = find(db, Feedback, feedback_id)
    if data.reply is not None:
        item.reply = data.reply
        item.replied_at = datetime.now(timezone.utc)
        item.is_resolved = True
    if data.is_resolved is not None:
        item.is_resolved = data.is_resolved
    db.commit()
    return item
