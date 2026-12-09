"""Basic import check. Run: python smoke_test.py"""
from app.config import settings
from app.services.auth import AuthService
from app.services.pharmacy import PharmacyService
from app.services.ai import AIService
print("RescueJah Pharmacy modules imported successfully.")
print("Supabase configured:", bool(settings.supabase_url and settings.supabase_key))
