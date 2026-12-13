
import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv(
        "APP_NAME",
        "RescueJah Pharmacy"
    )

    supabase_url: str = os.getenv(
        "SUPABASE_URL", ""
    ).strip()

    supabase_anon_key: str = os.getenv(
        "SUPABASE_ANON_KEY", ""
    ).strip()

    openai_api_key: str = os.getenv(
        "OPENAI_API_KEY", ""
    ).strip()

    openai_model: str = os.getenv(
        "OPENAI_MODEL",
        "gpt-4.1-mini"
    ).strip()

    paystack_secret_key: str = os.getenv(
        "PAYSTACK_SECRET_KEY", ""
    ).strip()

    paystack_callback_url: str = os.getenv(
        "PAYSTACK_CALLBACK_URL", ""
    ).strip()

    environment: str = os.getenv(
        "ENVIRONMENT",
        "production"
    ).strip()


settings = Settings()
