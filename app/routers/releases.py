# EN: File download.
# VI: Tải tệp.
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from ..deps import Db, OptionalUser
from ..models import Download, Release, Order
from sqlalchemy import select

router = APIRouter(prefix="/releases", tags=["Phiên bản"])


# EN: Records the download, then redirects to the real file. The file is hosted elsewhere, so
# this server sends no large data.
# VI: Ghi nhận lượt tải rồi chuyển đến tệp thật. Tệp nằm ở nơi khác nên máy chủ này không phải
# gửi dữ liệu lớn.
@router.get("/{release_id}/download", status_code=302)
def download(release_id: int, db: Db, user: OptionalUser):
    release = db.get(Release, release_id)
    if release is None or not release.is_published:
        raise HTTPException(404, "Không tìm thấy phiên bản")
    # Delisting stops new sales. Unpublishing a release revokes that file for everyone.
    if not release.product.is_published:
        if not user or not db.scalar(select(Order.id).where(
            Order.product_id == release.product_id, Order.user_id == user.id, Order.status == "paid"
        )):
            raise HTTPException(404, "Không tìm thấy phiên bản")
    elif release.product.price:
        if not user:
            raise HTTPException(401, "Hãy đăng nhập để tải")
        if not user.is_admin and not db.scalar(select(Order.id).where(
            Order.product_id == release.product_id, Order.user_id == user.id, Order.status == "paid"
        )):
            raise HTTPException(403, "Đơn hàng chưa được xác nhận")
    db.add(Download(release_id=release.id, user_id=user.id if user else None))
    db.commit()
    return RedirectResponse(
        release.download_url, status_code=302, headers={"Cache-Control": "no-store"}
    )
