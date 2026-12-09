from app.services.db import get_supabase

class AuthService:
    def __init__(self):
        self.client = None
        self.user = None

    def _db(self):
        if self.client is None:
            self.client = get_supabase()
        return self.client

    def sign_up(self, email, password, full_name, phone):
        result = self._db().auth.sign_up({"email": email, "password": password})
        user = result.user
        if user:
            self._db().table("profiles").upsert({
                "id": user.id, "full_name": full_name, "phone": phone,
                "role": "customer"
            }).execute()
        return result

    def sign_in(self, email, password):
        result = self._db().auth.sign_in_with_password({"email": email, "password": password})
        self.user = result.user
        return result

    def sign_out(self):
        if self.client:
            try:
                self.client.auth.sign_out()
            finally:
                self.user = None

    def current_profile(self):
        if not self.user:
            return None
        response = self._db().table("profiles").select("*").eq("id", self.user.id).single().execute()
        return response.data
