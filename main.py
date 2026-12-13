
import os
import flet as ft

from config import settings
from auth import AuthService
from pharmacy import PharmacyService
from ai import AIService
from ui import notify

from screens import login_screen, pharmacist_dashboard
from admin_screens import admin_dashboard
from client_screens import customer_home


def main(page: ft.Page):
    page.title = settings.app_name
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.bgcolor = "#F3F6FA"

    # Create an isolated authentication client for this page session.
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
                            "Check SUPABASE_URL and SUPABASE_ANON_KEY "
                            "in your Render environment settings."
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

    # Services belong to this user's page session.
    pharmacy = PharmacyService(auth.client)
    ai = AIService()

    def logout():
        auth.sign_out()
        login_screen(page, auth, on_login)

    def on_login(profile):
        if not profile:
            notify(page, "Your pharmacy profile could not be loaded.")
            login_screen(page, auth, on_login)
            return

        role = (profile.get("role") or "customer").lower()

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

    # Restore an existing authenticated session if possible.
    if auth.user:
        try:
            profile = auth.current_profile()

            if profile:
                on_login(profile)
            else:
                login_screen(page, auth, on_login)

        except Exception:
            login_screen(page, auth, on_login)

    else:
        login_screen(page, auth, on_login)


if __name__ == "__main__":
    ft.run(
        main,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000"))
    )
