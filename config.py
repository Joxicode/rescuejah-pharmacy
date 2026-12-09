import os
from dataclasses import dataclass

@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "RescueJah Pharmacy")
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_key: str = os.getenv("SUPABASE_ANON_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    paystack_secret_key: str = os.getenv("PAYSTACK_SECRET_KEY", "")
    paystack_callback_url: str = os.getenv("PAYSTACK_CALLBACK_URL", "")
    admin_email: str = os.getenv("ADMIN_EMAIL", "")
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")
    environment: str = os.getenv("ENVIRONMENT", "development")

settings = Settings()
