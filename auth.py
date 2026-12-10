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
            'options': {'data': {'full_name': full_name.strip(), 'phone': phone.strip()}},
        })
        self.user = result.user
        # pharmacy_create_profile() in Supabase creates pharmacy_profiles.
        # Never write to a generic profiles table or allow role selection here.
        return result

    def sign_in(self, email: str, password: str):
        result = self.client.auth.sign_in_with_password({
            'email': email.strip().lower(), 'password': password
        })
        self.user = result.user
        return result

    def current_profile(self):
        if not self.user:
            return None
        result = (self.client.table('pharmacy_profiles').select('*')
                  .eq('id', self.user.id).maybe_single().execute())
        return result.data

    def sign_out(self):
        try:
            self.client.auth.sign_out()
        finally:
            self.user = None
