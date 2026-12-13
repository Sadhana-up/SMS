from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CRX_", env_file=".env", extra="ignore")

    app_name: str = "CRX Explainer"
    fps: int = 30
    width: int = 1920
    height: int = 1080
    adk_model: str = "gemini-flash-latest"


settings = Settings()
