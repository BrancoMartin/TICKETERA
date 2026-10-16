from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+psycopg2://festival:festival@localhost:5432/festival_wachin"

    # App
    APP_NAME: str = "Festival Wachin API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # URLs
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"
    FRONTEND_PUBLIC_URL: str = "http://localhost:3000"

    # Mercado Pago
    MERCADO_PAGO_ACCESS_TOKEN: str = "APP_USR-5411121407538575-101611-bf53dd292dfcf7691b8dcb75d4727dde-3767586703"
    MERCADO_PAGO_PUBLIC_KEY: str = "APP_USR-cf15a2da-143c-4578-af13-1a52e190853c"
    MERCADO_PAGO_WEBHOOK_SECRET: str = "88a88625c880e849f05ebed5f5738332f24d0ccc450951888fda070592e6da90"

    # Security
    SCANNER_SECRET: str = "Ddtwq3-JoR-A9ZPmG2J0IOFDbf3fAwXS3ppAAfRZa-s"

    # Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
