"""
core/database.py
════════════════
Supabase client singleton — lazy-initialized, shared across the app.
"""

from typing import Optional
from supabase import create_client, Client as SupabaseClient
from config.settings import SUPABASE_URL, SUPABASE_KEY

_supabase: Optional[SupabaseClient] = None


def get_supabase() -> SupabaseClient:
    """Return the shared Supabase client, initializing it on first call."""
    global _supabase
    if _supabase is None:
        if not SUPABASE_URL or not SUPABASE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be set in .env")
        _supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase
