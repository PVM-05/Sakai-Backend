# EN: Public product pages. Hidden products are treated as if they did not exist.
# VI: Trang sản phẩm công khai. Sản phẩm đang ẩn được coi như không tồn tại.
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from ..deps import Db
from ..models import Product, Release
from ..schemas import ProductDetailOut, ProductOut, ReleaseOut

router = APIRouter(prefix="/products", tags=["Sản phẩm"])


@router.get("", response_model=list[ProductOut])
def list_products(db: Db):
    return db.scalars(select(Product).where(Product.is_published).order_by(Product.id)).all()


# EN: Returns one product together with its published versions, newest first.
# VI: Trả về một sản phẩm kèm các phiên bản đang hiện, bản mới nhất đứng trước.
@router.get("/{slug}", response_model=ProductDetailOut)
def get_product(slug: str, db: Db):
    product = db.scalar(select(Product).where(Product.slug == slug, Product.is_published))
    if product is None:
        raise HTTPException(404, "Không tìm thấy sản phẩm")
    releases = db.scalars(
        select(Release)
        .where(Release.product_id == product.id, Release.is_published)
        .order_by(Release.created_at.desc())
    )
    result = ProductDetailOut.model_validate(product)
    result.releases = [ReleaseOut.model_validate(release) for release in releases]
    return result
