from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    environment: str = Field("development", env="ENVIRONMENT")
    database_url: str = Field(..., env="DATABASE_URL")

    twilio_account_sid: str = Field(..., env="TWILIO_ACCOUNT_SID")
    twilio_auth_token: str = Field(..., env="TWILIO_AUTH_TOKEN")
    twilio_from_number: str = Field(..., env="TWILIO_FROM_NUMBER")

    stripe_api_key: str = Field(..., env="STRIPE_API_KEY")
    stripe_webhook_secret: str = Field(..., env="STRIPE_WEBHOOK_SECRET")

    google_client_id: str = Field(..., env="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(..., env="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(..., env="GOOGLE_REDIRECT_URI")

    calendly_api_token: str | None = Field(None, env="CALENDLY_API_TOKEN")

    ai_provider: str = Field("openai", env="AI_PROVIDER")
    ai_api_key: str = Field(..., env="AI_API_KEY")

    class Config:
        case_sensitive = False


settings = Settings()
