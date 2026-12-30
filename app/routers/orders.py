from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from ..deps import AdminUser, CurrentUser, Db
from ..models import Order, Product
from ..schemas import Output, ProductOut, UtcDatetime

router = APIRouter(tags=["Đơn hàng"])


class Purchase(BaseModel):
    product_id: int
    price: int = Field(gt=0, strict=True)


class Decision(BaseModel):
    status: Literal["paid", "cancelled"]


class OrderOut(Output):
    id: int
    price: int
    product: ProductOut
    status: str
    created_at: UtcDatetime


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


@router.get("/admin/orders", response_model=list[AdminOrder])
def list_orders(user: AdminUser, db: Db):
    return [
        AdminOrder(**OrderOut.model_validate(row).model_dump(), email=row.user.email)
        for row in db.scalars(query.options(joinedload(Order.user)))
    ]


@router.patch("/admin/orders/{order_id}", status_code=204)
def decide(order_id: int, data: Decision, user: AdminUser, db: Db):
    result = db.execute(update(Order).where(
        Order.id == order_id, Order.status == "pending"
    ).values(status=data.status, active=True if data.status == "paid" else None))
    if not result.rowcount:
        raise HTTPException(409, "Đơn không tồn tại hoặc đã xử lý")
    db.commit()
