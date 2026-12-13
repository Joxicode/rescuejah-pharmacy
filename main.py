
import os
import flet as ft

from config import settings
from auth import AuthService
from pharmacy import PharmacyService
from ai import AIService
from ui import notify

# Existing login and pharmacist screens
from screens import login_screen, pharmacist_dashboard, notify

# Dedicated admin and customer screens
from admin_screens import admin_dashboard
from client_screens import customer_home


def main(page: ft.Page):
    page.title = settings.app_name
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.bgcolor = "#F3F6FA"

    # Initialize authentication
    try:
        auth = AuthService()

    except Exception as exc:
        page.add(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Icon(
                            ft.Icons.ERROR_OUTLINE,
                            size=48,
                            color=ft.Colors.RED_700
                        ),
                        ft.Text(
                            "RescueJah Pharmacy configuration error",
                            size=22,
                            weight=ft.FontWeight.BOLD
                        ),
                        ft.Text(str(exc)),
                        ft.Text(
                            "Add the required Supabase URL and anon key "
                            "to your Render environment settings."
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=30,
                alignment=ft.Alignment.CENTER,
                expand=True,
            )
        )
        return

    # Initialize application services
    pharmacy = PharmacyService(auth.client)
    ai = AIService()

    # Logout handler
    def logout():
        auth.sign_out()
        login_screen(page, auth, on_login)

    # Dashboard routing after successful login
    def on_login(profile):
        role = profile.get("role", "customer")

        if role == "admin":
            admin_dashboard(
                page,
                profile,
                pharmacy,
                logout,
                auth
            )

        elif role in ("pharmacist", "staff"):
            pharmacist_dashboard(
                page,
                profile,
                pharmacy,
                logout
            )

        else:
            customer_home(
                page,
                profile,
                pharmacy,
                ai,
                logout,
                auth
            )

    # Display login screen
    login_screen(page, auth, on_login)


if __name__ == "__main__":
    ft.run(
        main,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000"))
    )
