from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Rental App API"
    debug: bool = True

    # Database
    database_url: str = "sqlite:///./rental.db"

    # Security
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60 * 24
    algorithm: str = "HS256"

    model_config = {
        "env_file": ".env",
        "case_sensitive": False,
    }


settings = Settings()
