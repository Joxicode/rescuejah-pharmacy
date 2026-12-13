from db import create_supabase_client


class AuthService:
    def __init__(self):
        self.client = create_supabase_client()
        self.user = None

    def sign_up(self, email: str, password: str, full_name: str, phone: str = ''):
        if not email or not password or not full_name:
            raise ValueError('Full name, email and password are required.')
        if len(password) < 8:
            raise ValueError('Use a password with at least 8 characters.')
        result = self.client.auth.sign_up({
            'email': email.strip().lower(),
            'password': password,
            'options': {'data': {'full_name': full_name.strip(), 'phone': (phone or '').strip()}},
        })
        # pharmacy_create_profile() trigger in Supabase creates pharmacy_profiles.
        # Never allow role selection here.
        return result

    def sign_in(self, email: str, password: str):
        if not email or not password:
            raise ValueError('Enter your email and password.')
        result = self.client.auth.sign_in_with_password({
            'email': email.strip().lower(), 'password': password
        })
        if not result or not result.user:
            raise ValueError('Sign-in failed. Check your email and password.')
        self.user = result.user
        return result

    def current_profile(self):
        if not self.user:
            return None
        result = (self.client.table('pharmacy_profiles').select('*')
                  .eq('id', self.user.id).limit(1).execute())
        rows = (result.data if result else None) or []
        return rows[0] if rows else None

    @property
    def email(self):
        return getattr(self.user, 'email', '') or ''

    def update_password(self, new_password: str):
        if len(new_password or '') < 8:
            raise ValueError('Use a password with at least 8 characters.')
        self.client.auth.update_user({'password': new_password})

    def sign_out(self):
        try:
            self.client.auth.sign_out()
        finally:
            self.user = None
