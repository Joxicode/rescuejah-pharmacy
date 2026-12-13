import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()  # local runs: read .env (Render uses real environment variables)
except ImportError:
    pass


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv('APP_NAME', 'RescueJah Pharmacy')
    supabase_url: str = os.getenv('SUPABASE_URL', '').strip()
    supabase_anon_key: str = os.getenv('SUPABASE_ANON_KEY', '').strip()
    openai_api_key: str = os.getenv('OPENAI_API_KEY', '').strip()
    openai_model: str = os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
    paystack_secret_key: str = os.getenv('PAYSTACK_SECRET_KEY', '').strip()
    paystack_callback_url: str = os.getenv('PAYSTACK_CALLBACK_URL', '').strip()
    bank_name: str = os.getenv('BANK_NAME', 'Demo Bank')
    bank_account_name: str = os.getenv('BANK_ACCOUNT_NAME', 'RescueJah Pharmacy (Demo)')
    bank_account_number: str = os.getenv('BANK_ACCOUNT_NUMBER', '0123456789')
    timezone: str = os.getenv('TIMEZONE', 'Africa/Lagos')
    environment: str = os.getenv('ENVIRONMENT', 'production')


settings = Settings()
