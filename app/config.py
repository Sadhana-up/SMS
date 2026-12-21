from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CRX_", env_file=".env", extra="ignore")

    app_name: str = "CRX Explainer"
    fps: int = 30
    width: int = 1920
    height: int = 1080
    adk_model: str = "gemini-flash-latest"

    auth_db_path: str = "data/auth.db"
    session_ttl_seconds: int = 60 * 60 * 24 * 7
    base_url: str = "http://127.0.0.1:8000"
    google_client_id: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_CLIENT_ID", "CRX_GOOGLE_CLIENT_ID"),
    )
    google_client_secret: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_CLIENT_SECRET", "CRX_GOOGLE_CLIENT_SECRET"),
    )


settings = Settings()
