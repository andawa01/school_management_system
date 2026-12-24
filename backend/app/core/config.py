from functools import lru_cache

from pydantic import model_validator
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
    # Connection pool settings for the API and worker processes.
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_POOL_TIMEOUT: int = 30
    DATABASE_POOL_RECYCLE_SECONDS: int = 1800

    # Redis connection for the ARQ worker queue.
    REDIS_URL: str = "redis://localhost:6379/0"

    # Request logging and response headers.
    LOG_REQUEST_BODY: bool = False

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
    LOGIN_MAX_FAILED_ATTEMPTS_PER_IP: int = 20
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

    # Transactional email (Resend).
    # Without RESEND_API_KEY, reset links are written to the log in DEBUG.
    RESEND_API_KEY: str | None = None
    EMAIL_FROM: str = "Pinecrest Academy <onboarding@resend.dev>"
    EMAIL_TIMEOUT_SECONDS: float = 10.0
    FRONTEND_URL: str = "http://localhost:5173"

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

    # PostgreSQL backups. Separate credentials are used for pg_dump in production.
    BACKUP_DB_USER: str | None = None
    BACKUP_DB_PASSWORD: str | None = None
    BACKUP_LOCAL_DIR: str = "/var/backups/school-management"
    BACKUP_GPG_RECIPIENT: str | None = None
    BACKUP_GPG_HOME: str | None = None
    BACKUP_S3_BUCKET: str | None = None
    BACKUP_S3_PREFIX: str = "postgres"
    BACKUP_S3_REGION: str = "us-east-1"
    BACKUP_S3_ENDPOINT_URL: str | None = None
    BACKUP_S3_ACCESS_KEY_ID: str | None = None
    BACKUP_S3_SECRET_ACCESS_KEY: str | None = None
    BACKUP_RETENTION_DAYS: int = 30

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

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def backup_uses_s3(self) -> bool:
        return bool(self.BACKUP_S3_BUCKET)

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        """Reject unsafe combinations before a production process starts."""

        if not self.is_production:
            return self

        errors: list[str] = []

        if self.DEBUG:
            errors.append("DEBUG must be false in production.")

        if (
            not self.FRONTEND_URL.startswith("https://")
            or "localhost" in self.FRONTEND_URL
            or "127.0.0.1" in self.FRONTEND_URL
        ):
            errors.append(
                "FRONTEND_URL must be an explicit https:// address in production."
            )

        if not self.RESEND_API_KEY:
            errors.append("RESEND_API_KEY is required in production.")

        if not self.EMAIL_FROM or "onboarding@resend.dev" in self.EMAIL_FROM:
            errors.append(
                "EMAIL_FROM must use a verified sender address in production."
            )

        if not self.COOKIE_SECURE:
            errors.append("COOKIE_SECURE must be true in production.")

        allowed_origins = self.cors_origin_list

        if not allowed_origins or any(
            origin == "*"
            or "localhost" in origin
            or "127.0.0.1" in origin
            or not origin.startswith("https://")
            for origin in allowed_origins
        ):
            errors.append(
                "CORS_ORIGINS must list explicit https:// origins in production."
            )

        if len(self.JWT_SECRET_KEY) < 32 or "paste_your" in self.JWT_SECRET_KEY.lower():
            errors.append("JWT_SECRET_KEY must be a strong generated secret.")

        if "paste_your" in self.MFA_SECRET_ENCRYPTION_KEY.lower():
            errors.append("MFA_SECRET_ENCRYPTION_KEY must be a generated Fernet key.")

        if not self.storage_uses_s3 or any(
            not value
            for value in (
                self.S3_BUCKET,
                self.S3_ACCESS_KEY_ID,
                self.S3_SECRET_ACCESS_KEY,
            )
        ):
            errors.append(
                "S3 storage with bucket and credentials is required in production."
            )

        if not self.BACKUP_GPG_RECIPIENT:
            errors.append("BACKUP_GPG_RECIPIENT is required in production.")

        if not self.BACKUP_S3_BUCKET:
            errors.append("BACKUP_S3_BUCKET is required in production.")

        if not self.BACKUP_DB_USER or not self.BACKUP_DB_PASSWORD:
            errors.append(
                "BACKUP_DB_USER and BACKUP_DB_PASSWORD are required in production."
            )

        if errors:
            raise ValueError(" ".join(errors))

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
