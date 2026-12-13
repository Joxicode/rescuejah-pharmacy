
from supabase import Client, create_client
from config import settings


def create_supabase_client() -> Client:
    """
    Create an isolated Supabase client for each Flet user session.

    Never share a mutable authenticated client globally between users.
    """

    if not settings.supabase_url or not settings.supabase_anon_key:
        raise RuntimeError(
            "Set SUPABASE_URL and SUPABASE_ANON_KEY "
            "in Render environment variables."
        )

    return create_client(
        settings.supabase_url,
        settings.supabase_anon_key
    )
