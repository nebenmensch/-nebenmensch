from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    public_base_url: str = ""
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""

    openai_api_key: str = ""
    openai_model: str = "gpt-5.4"

    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
