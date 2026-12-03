from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "local"
    firebase_project_id: str | None = None
    firebase_auth_emulator_host: str | None = None
    firestore_emulator_host: str | None = None
    allowed_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173"]
    api_v1_prefix: str = "/api/v1"


settings = Settings()
