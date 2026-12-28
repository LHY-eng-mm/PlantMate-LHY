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
    dashscope_vision_model: str = "qwen3-vl-plus"
    qweather_key: str = ""
    qweather_api_key: str = ""
    qweather_api_host: str = ""
    weather_city: str = "南宁"
    weather_rain_mm: float = 10.0
    weather_heat_c: int = 35
    weather_cold_c: int = 5
    weather_wind_level: int = 6
    model_config = SettingsConfigDict(env_file=str(Path(__file__).resolve().parents[3] / ".env"), extra="ignore")

    @property
    def cors_list(self) -> list[str]:
        return [x.strip() for x in self.cors_origins.split(",") if x.strip()]

    @property
    def weather_key(self) -> str:
        """优先取非空的天气 key（兼容 QWEATHER_KEY / QWEATHER_API_KEY）。"""
        return self.qweather_key or self.qweather_api_key

    @property
    def weather_base_url(self) -> str:
        """去除末尾斜杠；为空时用官方默认；缺少协议时补 https://。"""
        host = (self.qweather_api_host or "").strip().rstrip("/")
        if not host:
            host = "https://devapi.qweather.com"
        elif "://" not in host:
            host = "https://" + host
        return host


@lru_cache
def get_settings() -> Settings:
    return Settings()
