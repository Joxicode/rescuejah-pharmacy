
from db import create_supabase_client


class AuthService:
    def __init__(self):
        self.client = create_supabase_client()
        self.user = None

        # Restore the authenticated user when a valid session exists.
        try:
            result = self.client.auth.get_user()
            self.user = getattr(result, "user", None)
        except Exception:
            self.user = None

    @property
    def email(self):
        if not self.user:
            return ""

        return getattr(self.user, "email", "") or ""

    @property
    def user_id(self):
        if not self.user:
            return None

        return getattr(self.user, "id", None)

    def sign_up(
        self,
        email: str,
        password: str,
        full_name: str,
        phone: str = ""
    ):
        if not email or not password or not full_name:
            raise ValueError(
                "Full name, email and password are required."
            )

        email = email.strip().lower()
        full_name = full_name.strip()
        phone = (phone or "").strip()

        if len(password) < 8:
            raise ValueError(
                "Use a password with at least 8 characters."
            )

        result = self.client.auth.sign_up({
            "email": email,
            "password": password,
            "options": {
                "data": {
                    "full_name": full_name,
                    "phone": phone
                }
            }
        })

        # Supabase creates the pharmacy profile through
        # the pharmacy_create_profile() database trigger.
        # Users cannot select their own account role.

        if result and getattr(result, "user", None):
            self.user = result.user

        return result

    def sign_in(self, email: str, password: str):
        if not email or not password:
            raise ValueError(
                "Enter your email and password."
            )

        result = self.client.auth.sign_in_with_password({
            "email": email.strip().lower(),
            "password": password
        })

        user = getattr(result, "user", None)

        if not user:
            raise ValueError(
                "Sign-in failed. Check your email and password."
            )

        self.user = user

        return result

    def current_profile(self):
        if not self.user:
            return None

        result = (
            self.client
            .table("pharmacy_profiles")
            .select("*")
            .eq("id", self.user.id)
            .limit(1)
            .execute()
        )

        rows = result.data or []

        if not rows:
            return None

        return rows[0]

    def update_password(self, new_password):
        if not self.user:
            raise ValueError(
                "You must be logged in to change your password."
            )

        if not new_password or len(new_password) < 8:
            raise ValueError(
                "Your new password must contain at least 8 characters."
            )

        result = self.client.auth.update_user({
            "password": new_password
        })

        if getattr(result, "user", None):
            self.user = result.user

        return result

    def sign_out(self):
        try:
            self.client.auth.sign_out()
        finally:
            self.user = None
