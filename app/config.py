"""配置：所有敏感信息从 .env 读取，不进 Git。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 火山方舟
    ARK_API_KEY: str = ""
    ARK_MODEL_LITE: str = "doubao-seed-2-1-lite-260915"
    ARK_MODEL_PRO: str = "doubao-seed-2-1-pro-260915"
    ARK_BASE_URL: str = "https://ark.cn-beijing.volces.com/api/v3"

    # 数据库
    DATABASE_URL: str = "sqlite:///./pork_stall.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
