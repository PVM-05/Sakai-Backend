# EN: Application settings. Values come from environment variables or the .env file, so
# secrets never live in the source code.
# VI: Cấu hình ứng dụng. Giá trị lấy từ biến môi trường hoặc tệp .env, nên khóa bí mật không
# nằm trong mã nguồn.
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        # EN: Keeps the key and the database password out of error messages.
        # VI: Không để lộ khóa và mật khẩu cơ sở dữ liệu trong thông báo lỗi.
        hide_input_in_errors=True,
    )

    # EN: Signs the login token. The application refuses to start when the key is missing or
    # shorter than 32 characters.
    # VI: Dùng để ký mã đăng nhập. Ứng dụng không khởi động nếu thiếu khóa hoặc khóa ngắn hơn
    # 32 ký tự.
    secret_key: str = Field(min_length=32)
    # EN: PostgreSQL only, for example postgresql+psycopg://user:password@localhost:5432/sakai
    # VI: Chỉ dùng PostgreSQL, ví dụ postgresql+psycopg://user:password@localhost:5432/sakai
    database_url: str = Field(pattern=r"^postgresql\+psycopg://")
    # EN: Account that receives bank transfers, shown to buyers with an unpaid order. When any of
    # these is empty, the website says that instructions are sent by email.
    # VI: Tài khoản nhận chuyển khoản, hiện cho người có đơn chưa thanh toán. Thiếu một trong ba
    # giá trị thì website báo hướng dẫn được gửi qua email.
    bank_name: str = ""
    bank_account: str = ""
    bank_holder: str = ""
    # EN: Set to true in production so the browser only sends the cookie over HTTPS.
    # VI: Đặt true khi chạy thật để trình duyệt chỉ gửi cookie qua HTTPS.
    cookie_secure: bool = False
    access_token_expire_minutes: int = 15  # 15 phut
    refresh_token_expire_days: int = 7  # 7 ngay
    # EN: How long a replaced refresh token still works, so tabs that refresh together stay
    # logged in.
    # VI: Token refresh vừa được thay còn dùng được bao lâu, để các thẻ cùng làm mới phiên
    # không bị đăng xuất.
    refresh_reuse_grace_seconds: int = 10



settings = Settings()
