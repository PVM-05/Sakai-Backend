# Sakai Backend

API cho website phân phối các sản phẩm của Sakai. Viết bằng FastAPI, SQLAlchemy và Alembic. Giao diện nằm ở [Sakai Frontend](https://github.com/PVM-05/Sakai-Frontend).

## Chạy trên máy

Cần Python 3.12 và PostgreSQL. Tạo cơ sở dữ liệu trống tên `sakai`, đổi `18` theo phiên bản PostgreSQL trên máy:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -U postgres sakai
```

Mở PowerShell tại thư mục này:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Trong `.env`, dán chuỗi vừa in vào `SECRET_KEY` và điền mật khẩu PostgreSQL vào `DATABASE_URL`, rồi chạy tiếp:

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

Kiểm thử tự tạo cơ sở dữ liệu riêng có tên kết thúc bằng `_test`, ví dụ `sakai_test`, và làm trống nó trước mỗi bài. Tài khoản PostgreSQL trong `DATABASE_URL` cần quyền tạo cơ sở dữ liệu ở lần chạy đầu.

## Dữ liệu

| Bảng | Nội dung |
| --- | --- |
| `users` | Tài khoản và quyền quản trị |
| `products` | Sản phẩm hiển thị trên website |
| `releases` | Phiên bản và liên kết tải của từng sản phẩm |
| `downloads` | Lượt tải |
| `login_attempts` | Các lần đăng nhập sai trong vài phút gần nhất |
| `feedback` | Góp ý, báo lỗi và câu trả lời |

Khi sửa `app/models.py`, tạo bước chuyển đổi mới:

```powershell
.\venv\Scripts\python.exe -m alembic revision --autogenerate -m "mo ta thay doi"
.\venv\Scripts\python.exe -m alembic upgrade head
```

## Khi đưa lên mạng

- Đặt `DATABASE_URL` tới PostgreSQL trên máy chủ, giữ phần đầu `postgresql+psycopg://`, và `COOKIE_SECURE=true`.
- Dùng `SECRET_KEY` riêng, không dùng lại khóa trên máy.
- Backend chặn đăng nhập sau 5 lần sai trong 5 phút, đếm theo email. Thêm giới hạn theo địa chỉ IP ở máy chủ trung gian để chặn người thử nhiều email khác nhau.

## Cửa hàng

Chạy Alembic trước khi khởi động API. Migration 6ff9037890ef giữ sản phẩm cũ ở nhóm Tool, giá 0. Đơn mua lưu giá tại thời điểm gửi. Quản trị viên liên hệ theo email và đối soát thủ công. Xác nhận đã nhận tiền sẽ mở các phiên bản đã công bố cho tài khoản đó. Nếu không có bản phát hành, người bán cần gửi tệp qua email. Chưa có cổng thanh toán hoặc gửi thư tự động. Máy chủ chuyển hướng đến URL tải, nên người mua có thể chia sẻ URL đích. Dùng kho riêng và liên kết ký ngắn hạn trước khi phân phối tệp cần bảo vệ.

Chạy cửa hàng thử trong một cửa sổ PowerShell riêng, tách khỏi dữ liệu thật bằng các biến môi trường sau. Tên cơ sở dữ liệu phải kết thúc bằng `_demo`. Thay `MAT_KHAU` bằng mật khẩu PostgreSQL.

~~~powershell
& "C:\Program Files\PostgreSQL\18\bin\createdb.exe" -U postgres sakai_demo
$env:DATABASE_URL = "postgresql+psycopg://postgres:MAT_KHAU@localhost:5432/sakai_demo"
$env:COOKIE_SECURE = "false"
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m app.demo
.\venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
~~~

Dữ liệu demo chỉ có tên, mô tả và giá minh họa, không có tệp phát hành. Tạo tài khoản quản trị bằng app.create_admin trong môi trường tương ứng.

## Nội dung sản phẩm và thư viện

Chạy Alembic upgrade head trước khi khởi động máy chủ. Migration 18e2b931c47a thêm products.showcase, chuyển nội dung các trang mẫu hiện có và giữ nguyên giá, đơn hàng, tài khoản. Trường showcase trong API quản trị gồm features, needs, guide và media. Gửi đủ đối tượng để thay nội dung. Bỏ qua trường này để giữ nội dung cũ khi cập nhật từ client cũ.

GET /api/library yêu cầu đăng nhập và chỉ trả các sản phẩm có đơn đã thanh toán của tài khoản hiện tại. Ngừng bán ẩn sản phẩm khỏi danh mục. Người mua cũ vẫn được tải các bản đang công bố, kể cả sau khi đổi giá. Ẩn phiên bản ngừng cấp liên kết qua API cho bản đó. URL đích bên ngoài đã chia sẻ trước đó vẫn do nơi lưu trữ quản lý.
