"""
ScholarBrief — Configuration (loaded from .env)
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"  # override via GEMINI_MODEL in .env
    semantic_scholar_api_key: str = ""
    host: str = "0.0.0.0"
    port: int = 8000
    upload_dir: str = "uploads"
    max_upload_mb: int = 50

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
