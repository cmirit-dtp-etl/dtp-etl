from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import ClassVar

ENV_PATH = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
   
    
    db_dsn: str
    api_url: str

    model_config = SettingsConfigDict(
        env_file=f"{ENV_PATH}/.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

settings = Settings()
