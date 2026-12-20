from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "School Management System"
    APP_ENV: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    API_V1_PREFIX: str = "/api/v1"

    # Comma-separated list of allowed frontend origins.
    CORS_ORIGINS: str = "http://localhost:5173"

    DATABASE_URL: str
    # Optional database for tests. Defaults to DATABASE_URL with "_test"
    # added to the database name.
    TEST_DATABASE_URL: str | None = None

    # Redis connection for the ARQ worker queue.
    REDIS_URL: str = "redis://localhost:6379/0"

    # Transactional outbox retry policy.
    OUTBOX_MAX_ATTEMPTS: int = 5
    OUTBOX_RETRY_BACKOFF_SECONDS: int = 30

    # Authentication
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Sessions and cookies
    SESSION_INACTIVITY_MINUTES: int = 30
    ACCESS_TOKEN_COOKIE_NAME: str = "access_token"  # noqa: S105
    REFRESH_TOKEN_COOKIE_NAME: str = "refresh_token"  # noqa: S105
    CSRF_COOKIE_NAME: str = "csrf_token"  # noqa: S105
    CSRF_HEADER_NAME: str = "X-CSRF-Token"
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # Login throttling
    LOGIN_MAX_FAILED_ATTEMPTS: int = 5
    LOGIN_FAILURE_WINDOW_MINUTES: int = 15

    # Multi-factor authentication
    # Fernet key for the encrypted TOTP secrets. Keep it secret.
    MFA_SECRET_ENCRYPTION_KEY: str
    MFA_ISSUER: str = "School Management System"
    MFA_CHALLENGE_EXPIRE_MINUTES: int = 5
    MFA_RECOVERY_CODE_COUNT: int = 10
    MFA_REQUIRED_ROLES: str = "SCHOOL_ADMIN"

    # Password reset
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30

    # Private object storage (S3-compatible).
    # STORAGE_BACKEND: "auto", "s3" or "memory".
    # "auto" uses S3 when a bucket and keys are set, otherwise memory.
    # The memory backend is for development and tests only.
    STORAGE_BACKEND: str = "auto"
    S3_BUCKET: str | None = None
    S3_REGION: str = "us-east-1"
    S3_ENDPOINT_URL: str | None = None
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: str | None = None
    STORAGE_MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024

    # Report exports and dashboard cache.
    REPORT_EXPORT_EXPIRY_HOURS: int = 72
    REPORT_EXPORT_BACKGROUND_THRESHOLD: int = 500
    DASHBOARD_CACHE_TTL_SECONDS: int = 30
    STORAGE_ALLOWED_MIME_TYPES: str = (
        "application/pdf,image/jpeg,image/png,"
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def mfa_required_role_list(self) -> list[str]:
        roles = self.MFA_REQUIRED_ROLES.split(",")
        return [role.strip() for role in roles if role.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        origins = self.CORS_ORIGINS.split(",")
        return [origin.strip() for origin in origins if origin.strip()]

    @property
    def storage_allowed_mime_types(self) -> set[str]:
        types = self.STORAGE_ALLOWED_MIME_TYPES.split(",")
        return {mime.strip().lower() for mime in types if mime.strip()}

    @property
    def storage_uses_s3(self) -> bool:
        backend = self.STORAGE_BACKEND.strip().lower()

        if backend == "s3":
            return True

        if backend == "memory":
            return False

        return bool(self.S3_BUCKET and self.S3_ACCESS_KEY_ID)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
