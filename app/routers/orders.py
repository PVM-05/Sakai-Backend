from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, computed_field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from ..config import settings
from ..deps import AdminUser, CurrentUser, Db
from ..models import Order, Product
from ..schemas import Output, ProductOut, ReleaseOut, UtcDatetime

router = APIRouter(tags=["Đơn hàng"])


class Purchase(BaseModel):
    product_id: int
    price: int = Field(gt=0, strict=True)


class Decision(BaseModel):
    status: Literal["paid", "cancelled"]


class Payment(BaseModel):
    bank: str
    account: str
    holder: str


class OrderOut(Output):
    id: int
    price: int
    product: ProductOut
    status: str
    created_at: UtcDatetime

    # EN: Written in the transfer message, so a payment can be matched to its order.
    # VI: Ghi trong nội dung chuyển khoản để đối chiếu khoản tiền với đơn.
    @computed_field
    @property
    def code(self) -> str:
        return f"SAKAI{self.id}"

    @computed_field
    @property
    def payment(self) -> Payment | None:
        details = (settings.bank_name, settings.bank_account, settings.bank_holder)
        if self.status != "pending" or not all(details):
            return None
        return Payment(bank=details[0], account=details[1], holder=details[2])


class AdminOrder(OrderOut):
    email: str


@router.post("/orders", response_model=OrderOut, status_code=201)
def purchase(data: Purchase, user: CurrentUser, db: Db):
    product = db.get(Product, data.product_id)
    if not product or not product.is_published:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    if data.price != product.price:
        raise HTTPException(409, "Giá đã thay đổi. Hãy tải lại trang.")
    order = Order(user_id=user.id, product_id=product.id, price=product.price)
    db.add(order)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bạn đã đặt sản phẩm này. Xem đơn trong tài khoản.")
    return order


query = select(Order).options(joinedload(Order.product)).order_by(Order.id.desc())


@router.get("/orders", response_model=list[OrderOut])
def history(user: CurrentUser, db: Db):
    return db.scalars(query.where(Order.user_id == user.id)).all()


class LibraryItem(Output):
    id: int
    name: str
    category: str
    releases: list[ReleaseOut]


class LibraryEntry(Output):
    id: int
    created_at: UtcDatetime
    product: LibraryItem


@router.get("/library", response_model=list[LibraryEntry])
def library(user: CurrentUser, db: Db):
    return db.scalars(query.where(Order.user_id == user.id, Order.status == "paid")).all()


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: CurrentUser, db: Db):
    order = db.scalar(query.where(Order.id == order_id, Order.user_id == user.id))
    if order is None:
        raise HTTPException(404, "Không tìm thấy đơn hàng")
    return order


# EN: Changes the status only while the order is pending, so a buyer and an administrator acting
# at the same moment cannot overwrite each other.
# VI: Chỉ đổi trạng thái khi đơn còn chờ, nên người mua và quản trị thao tác cùng lúc không ghi đè
# lên nhau.
def close(db: Db, status: str, *conditions) -> None:
    result = db.execute(
        update(Order)
        .where(Order.status == "pending", *conditions)
        .values(status=status, active=True if status == "paid" else None)
    )
    if not result.rowcount:
        raise HTTPException(409, "Đơn không tồn tại hoặc đã xử lý")
    db.commit()


@router.post("/orders/{order_id}/cancel", status_code=204)
def cancel(order_id: int, user: CurrentUser, db: Db):
    close(db, "cancelled", Order.id == order_id, Order.user_id == user.id)


@router.get("/admin/orders", response_model=list[AdminOrder])
def list_orders(user: AdminUser, db: Db):
    return [
        AdminOrder(**OrderOut.model_validate(row).model_dump(), email=row.user.email)
        for row in db.scalars(query.options(joinedload(Order.user)))
    ]


@router.patch("/admin/orders/{order_id}", status_code=204)
def decide(order_id: int, data: Decision, user: AdminUser, db: Db):
    close(db, data.status, Order.id == order_id)
