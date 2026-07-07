"""Application configuration read from environment variables."""
import os


class Settings:
    app_name: str = os.environ.get("APP_NAME", "mini-api")
    max_notes: int = int(os.environ.get("MAX_NOTES", "100"))


settings = Settings()
