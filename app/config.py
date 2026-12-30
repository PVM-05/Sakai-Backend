# EN: Application settings. Values come from environment variables or the .env file, so
# secrets never live in the source code.
# VI: Cấu hình ứng dụng. Giá trị lấy từ biến môi trường hoặc tệp .env, nên khóa bí mật không
# nằm trong mã nguồn.
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # EN: Signs the login token. The application refuses to start when the key is missing or
    # shorter than 32 characters.
    # VI: Dùng để ký mã đăng nhập. Ứng dụng không khởi động nếu thiếu khóa hoặc khóa ngắn hơn
    # 32 ký tự.
    secret_key: str = Field(min_length=32)
    database_url: str = "sqlite:///./sakai.db"
    # EN: Set to true in production so the browser only sends the cookie over HTTPS.
    # VI: Đặt true khi chạy thật để trình duyệt chỉ gửi cookie qua HTTPS.
    cookie_secure: bool = False
    access_token_expire_minutes: int = 15  # 15 phut
    refesth_token_expire_days: int = 7  # 7 ngay
    


settings = Settings()
