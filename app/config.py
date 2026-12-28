from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    secret_key: str = Field(min_length=32)
    database_url: str = "sqlite:///./sakai.db"
    cookie_secure: bool = False
    session_hours: int = 24


settings = Settings()
