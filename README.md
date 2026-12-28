# Sakai Backend

API cho website phân phối các sản phẩm của Sakai. Viết bằng FastAPI, SQLAlchemy và Alembic. Giao diện nằm ở [Sakai Frontend](https://github.com/PVM-05/Sakai-Frontend).

## Chạy trên máy

Cần Python 3.12. Mở PowerShell tại thư mục này:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Dán chuỗi vừa in vào `SECRET_KEY` trong `.env`, rồi chạy tiếp:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m app.seed
.\venv\Scripts\python.exe -m app.create_admin email@cua-ban.com
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Tài liệu API nằm ở http://127.0.0.1:8000/docs.

## Kiểm thử

```powershell
.\venv\Scripts\python.exe -m pytest -q
```

## Dữ liệu

| Bảng | Nội dung |
| --- | --- |
| `users` | Tài khoản và quyền quản trị |
| `products` | Sản phẩm hiển thị trên website |
| `releases` | Phiên bản và liên kết tải của từng sản phẩm |
| `downloads` | Lượt tải |
| `feedback` | Góp ý và báo lỗi |

Khi sửa `app/models.py`, tạo bước chuyển đổi mới:

```powershell
.\venv\Scripts\python.exe -m alembic revision --autogenerate -m "mo ta thay doi"
.\venv\Scripts\python.exe -m alembic upgrade head
```

## Khi đưa lên mạng

- Đặt `DATABASE_URL=postgresql+psycopg://...` và `COOKIE_SECURE=true`.
- Dùng `SECRET_KEY` riêng, không dùng lại khóa trên máy.
- Thêm giới hạn số lần đăng nhập ở máy chủ trung gian. Backend chưa có phần này.
