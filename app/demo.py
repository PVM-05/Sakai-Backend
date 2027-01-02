"""Local sample catalogue. Use a dedicated demo database whose name ends with _demo."""
from sqlalchemy import select

from .database import SessionLocal, engine
from .models import Product
from .seed import DEFAULTS, main as seed_studio

if __name__ == "__main__":
    if not (engine.url.database or "").endswith("_demo"):
        raise SystemExit("Tên cơ sở dữ liệu demo phải kết thúc bằng _demo, ví dụ sakai_demo")
    seed_studio()
    with SessionLocal() as db:
        for slug, name, summary, description, price in [
            ("shorts-director", "Shorts Director", "Biến ý tưởng thành kịch bản video ngắn với lời thoại và góc máy.",
             "Skill mẫu cho trợ lý AI. Nhập chủ đề, thời lượng và đối tượng xem để lập danh sách cảnh quay, lời thoại và nhịp cắt.", 149000),
            ("animation-kit", "Animation Kit", "Lên storyboard và chia chuyển động cho từng cảnh phim hoạt hình.",
             "Skill mẫu hỗ trợ dựng hoạt hình. Từ kịch bản, chia cảnh thành các nhịp hành động và lập bảng kiểm bố cục, ánh sáng, chuyển động.", 249000),
        ]:
            if not db.scalar(select(Product).where(Product.slug == slug)):
                db.add(Product(slug=slug, showcase=DEFAULTS[slug], name=name, summary=summary, description=description,
                               price=price, category="skill", is_published=True))
        db.commit()
