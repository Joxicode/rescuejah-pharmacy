from supabase import Client, create_client
from config import settings


def create_supabase_client() -> Client:
    """Create one isolated Supabase client per Flet user session.

    Do not cache this client globally: its Auth session is mutable and must not
    be shared between different customers using the same Render process.
    """
    if not settings.supabase_url or not settings.supabase_anon_key:
        raise RuntimeError('Set SUPABASE_URL and SUPABASE_ANON_KEY in Render environment variables.')
    return create_client(settings.supabase_url, settings.supabase_anon_key)
