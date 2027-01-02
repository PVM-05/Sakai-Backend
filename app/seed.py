# EN: Adds the first product. Running it again is safe because it checks for an existing row.
# VI: Thêm sản phẩm đầu tiên. Chạy lại vẫn an toàn vì có kiểm tra dữ liệu đã tồn tại.
"""Thêm sản phẩm Sakai Studio nếu chưa có: python -m app.seed"""

import sys
import json
from pathlib import Path

DEFAULTS = json.loads(Path(__file__).with_name("showcase_defaults.json").read_text(encoding="utf8"))

from sqlalchemy import select

from .database import SessionLocal
from .models import Product

DESCRIPTION = """Sakai Studio gom các bước Việt hóa video vào một cửa sổ và xử lý trên máy của bạn.

Tải video hoặc âm thanh từ liên kết bạn được phép sử dụng.
Đọc chữ trên hình hoặc chuyển giọng nói thành tệp SRT.
Dịch từng câu, tìm câu còn trống và sửa trực tiếp trong bảng.
Khoanh vùng chữ trên video, phục hồi nền và chèn bản dịch.
Nhận diện người nói, phân vai và tạo giọng cho từng nhân vật.

Dành cho Windows 10 và Windows 11, bản 64 bit."""


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    with SessionLocal() as db:
        if db.scalar(select(Product).where(Product.slug == "sakai-studio")):
            print("Sakai Studio đã có sẵn.")
            return
        db.add(
            Product(
                slug="sakai-studio",
                showcase=DEFAULTS["sakai-studio"],
                name="Sakai Studio",
                summary="Ứng dụng Windows để xóa phụ đề, dịch và lồng tiếng video.",
                description=DESCRIPTION,
                image_path="/xoa-phu-de.webp",
                is_published=True,
            )
        )
        db.commit()
    print("Đã thêm Sakai Studio.")


if __name__ == "__main__":
    main()
