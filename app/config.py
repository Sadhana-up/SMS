from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CRX_", env_file=".env", extra="ignore")

    app_name: str = "CRX Explainer"
    fps: int = 30
    width: int = 1920
    height: int = 1080
    adk_model: str = "gemini-flash-latest"
    moderation_model: str = ""

    ask_user_limit: int = 10
    ask_user_window_seconds: int = 60 * 10
    ask_ip_limit: int = 20
    ask_ip_window_seconds: int = 60 * 10
    max_active_jobs_per_user: int = 2
    max_jobs: int = 200
    job_ttl_seconds: int = 60 * 60

    auth_db_path: str = "data/auth.db"
    session_ttl_seconds: int = 60 * 60 * 24 * 7
    session_short_ttl_seconds: int = 60 * 60 * 12
    session_update_age_seconds: int = 60 * 60 * 24
    email_verify_ttl_seconds: int = 60 * 60 * 24
    password_reset_ttl_seconds: int = 60 * 60
    base_url: str = "http://127.0.0.1:8000"
    google_client_id: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_CLIENT_ID", "CRX_GOOGLE_CLIENT_ID"),
    )
    google_client_secret: str = Field(
        default="",
        validation_alias=AliasChoices(
            "GOOGLE_CLIENT_SECRET", "CRX_GOOGLE_CLIENT_SECRET"
        ),
    )
    resend_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("RESEND_API_KEY", "CRX_RESEND_API_KEY"),
    )
    email_from: str = Field(
        default="CRX Explainer <noreply@example.com>",
        validation_alias=AliasChoices("EMAIL_FROM", "CRX_EMAIL_FROM"),
    )


settings = Settings()
