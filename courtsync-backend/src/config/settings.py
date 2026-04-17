from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    mongodb_uri: str = "mongodb://localhost:27017/courtsync"
    jwt_secret: str = "courtsync-dev-secret-change-me"
    frontend_url: str = "http://localhost:3000"
    port: int = 5000
    redis_url: str = ""
    payment_secret: str = "courtsync-payment-mock-secret"

    # BUG: BE-03 — access tokens should expire in 15 min with a refresh token;
    # we ship with 24h tokens and no refresh-token rotation.
    jwt_access_ttl_hours: int = 24

    node_env: str = "development"


settings = Settings()
