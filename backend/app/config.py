from __future__ import annotations
from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Jeevay Rana Brothers Stone Suppliers"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Database — PostgreSQL required (see docker-compose.yml)
    DATABASE_URL: str = "postgresql://hdmc_user:hdmc_secure_password@localhost:5432/hdmc"

    # Redis / Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    # Security / JWT
    SECRET_KEY: str = "change-this-to-a-very-long-random-string-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    # False only for local HTTP development — the refresh cookie must be Secure
    # (HTTPS-only) everywhere else. Set explicitly via .env; defaults safe (True).
    COOKIE_SECURE: bool = True

    # File Storage
    STORAGE_PATH: str = "./storage"
    UPLOAD_DIR: str = "./storage"  # legacy alias
    MAX_FILE_SIZE_MB: int = 10  # MB
    ALLOWED_EXTENSIONS: List[str] = ["pdf", "jpg", "jpeg", "png"]
    # When set, StorageService uploads to Cloudinary instead of local disk —
    # required on Vercel (serverless filesystem is ephemeral). Format:
    # cloudinary://<api_key>:<api_secret>@<cloud_name> (from the Cloudinary
    # dashboard's "API Environment variable").
    CLOUDINARY_URL: str = ""

    # Google sign-in (OAuth 2.0 Web client ID from Google Cloud Console).
    # Empty = the "Sign in with Google" button is hidden.
    GOOGLE_CLIENT_ID: str = ""

    # Outgoing email (verification codes, password reset). For Gmail:
    # SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER=<the gmail address>,
    # SMTP_PASSWORD=<16-letter Google App Password>. Empty = email is off and
    # sign-ups are approved without an email check.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    FRONTEND_URL: str = "https://hdmc-frontend.vercel.app"

    # Jeevay Rana Brothers Assistant chatbot. Google Gemini (free tier, aistudio.google.com) is
    # used when GEMINI_API_KEY is set, otherwise OpenAI. No key = chatbot hidden.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash"
    # used when the main model is overloaded (Google returns 503 at busy times)
    GEMINI_FALLBACK_MODEL: str = "gemini-3.1-flash-lite"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4.1-mini"

    # Observability
    SENTRY_DSN: str = ""

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
