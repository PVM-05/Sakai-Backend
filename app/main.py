# EN: Entry point of the API. It creates the application, defines the error format and
# connects the routers.
# VI: Điểm khởi đầu của API. Tệp này tạo ứng dụng, quy định dạng thông báo lỗi và nối các nhóm
# endpoint.
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .routers import orders, admin, auth, feedback, products, releases

app = FastAPI(title="Sakai API", version="0.1.0")

FIELD_MESSAGES = {
    "email": "Email không hợp lệ",
    "password": "Mật khẩu cần từ 8 đến 128 ký tự",
    "name": "Tên cần từ 1 đến 100 ký tự",
    "slug": "Đường dẫn chỉ gồm chữ thường không dấu, số và gạch ngang",
    "price": "Giá phải là số nguyên từ 0 đến 2 tỷ đồng",
    "src": "Chọn đường dẫn ảnh hoặc video trong thư mục public",
    "poster": "Ảnh bìa video phải nằm trong thư mục public",
    "features": "Nhập tối đa 12 tính năng",
    "needs": "Nhập tối đa 12 yêu cầu",
    "summary": "Mô tả ngắn cần từ 1 đến 300 ký tự",
    "description": "Mô tả quá dài",
    "image_path": "Đường dẫn ảnh phải có dạng /ten-anh.webp",
    "version": "Số phiên bản cần từ 1 đến 50 ký tự",
    "notes": "Ghi chú quá dài",
    "download_url": "Liên kết tải phải là địa chỉ https hợp lệ",
    "message": "Nội dung cần từ 1 đến 5000 ký tự",
    "reply": "Câu trả lời cần từ 1 đến 5000 ký tự",
}


# EN: Returns one readable message and never echoes the submitted data, which may include a
# password.
@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, error: RequestValidationError):
    """Báo lỗi bằng tiếng Việt và không gửi lại dữ liệu đã nhập, như mật khẩu."""
    fields = [str(item["loc"][-1]) for item in error.errors()]
    messages = [FIELD_MESSAGES.get(field, "Dữ liệu không hợp lệ") for field in fields]
    return JSONResponse({"detail": ". ".join(dict.fromkeys(messages))}, status_code=422)


for module in (auth, products, releases, feedback, admin, orders):
    app.include_router(module.router, prefix="/api")


# EN: Used by hosting services to check that the server is alive.
# VI: Dịch vụ máy chủ gọi địa chỉ này để biết API còn hoạt động.
@app.get("/api/health", tags=["Hệ thống"])
def health():
    return {"status": "ok"}
