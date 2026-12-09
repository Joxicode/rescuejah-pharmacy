import flet as ft
import os
from app.config import settings
from app.services.auth import AuthService
from app.services.pharmacy import PharmacyService
from app.services.ai import AIService
from app.ui.theme import build_theme
from app.ui.screens import login_screen, customer_home, pharmacist_dashboard, admin_dashboard

def main(page: ft.Page):
    page.title = "RescueJah Pharmacy"
    page.theme = build_theme()
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.scroll = ft.ScrollMode.AUTO
    page.window_min_width = 360
    page.window_min_height = 640

    auth = AuthService()
    pharmacy = PharmacyService()
    ai = AIService()

    def show_message(message, error=False):
        page.snack_bar = ft.SnackBar(
            content=ft.Text(message),
            bgcolor=ft.Colors.RED_700 if error else ft.Colors.GREEN_700,
        )
        page.snack_bar.open = True
        page.update()

    def route_to_home(user):
        role = user.get("role", "customer")
        if role == "admin":
            admin_dashboard(page, user, pharmacy, show_message, logout)
        elif role in ("pharmacist", "staff"):
            pharmacist_dashboard(page, user, pharmacy, show_message, logout)
        else:
            customer_home(page, user, pharmacy, ai, show_message, logout)

    def logout():
        auth.sign_out()
        login_screen(page, auth, show_message, route_to_home)

    login_screen(page, auth, show_message, route_to_home)

if __name__ == "__main__":
    ft.run(main, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
