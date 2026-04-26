from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Flask
    SECRET_KEY: str = "dev-secret-key"
    DEBUG: bool = False
    TESTING: bool = False

    # Database
    SQLALCHEMY_DATABASE_URI: str = (
        "postgresql://postgres:postgres@localhost:5432/taskdb"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False

    # JWT
    JWT_SECRET_KEY: str = "jwt-dev-secret-key"
    JWT_ACCESS_TOKEN_EXPIRES_SECONDS: int = 900  # 15 minutes
    JWT_REFRESH_TOKEN_EXPIRES_SECONDS: int = 604800  # 7 days

    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"

    # SendGrid
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = "noreply@taskapp.com"

    # App
    FRONTEND_URL: str = "http://localhost:3000"


settings = Settings()
