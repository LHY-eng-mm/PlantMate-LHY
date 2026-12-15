from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PlantMate API"
    environment: str = "development"
    database_url: str = "mysql+pymysql://root:123456@127.0.0.1:3306/plantmate?charset=utf8mb4"
    jwt_secret: str = "change-this-to-a-long-random-string"
    jwt_access_minutes: int = 30
    jwt_refresh_days: int = 14
    wechat_app_id: str = ""
    wechat_app_secret: str = ""
    wechat_mock_login: bool = True
    cors_origins: str = "http://localhost:5174,http://127.0.0.1:5174"
    upload_dir: str = "uploads"
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_model: str = "qwen-plus"
    model_config = SettingsConfigDict(env_file=str(Path(__file__).resolve().parents[3] / ".env"), extra="ignore")

    @property
    def cors_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
