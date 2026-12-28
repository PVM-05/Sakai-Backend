from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from ..deps import Db, OptionalUser
from ..models import Download, Release

router = APIRouter(prefix="/releases", tags=["Phiên bản"])


@router.get("/{release_id}/download", status_code=302)
def download(release_id: int, db: Db, user: OptionalUser):
    release = db.get(Release, release_id)
    if release is None or not (release.is_published and release.product.is_published):
        raise HTTPException(404, "Không tìm thấy phiên bản")
    db.add(Download(release_id=release.id, user_id=user.id if user else None))
    db.commit()
    return RedirectResponse(
        release.download_url, status_code=302, headers={"Cache-Control": "no-store"}
    )
