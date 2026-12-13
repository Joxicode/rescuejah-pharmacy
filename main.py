import os
import shutil
import tempfile
import time

import flet as ft

from admin_screens import admin_dashboard
from ai import AIService
from auth import AuthService
from client_screens import customer_home
from config import settings
from logo_assets import write_default_assets
from pharmacy import PharmacyService
from screens import login_screen, pharmacist_dashboard
from ui import BLUE, NAVY, WHITE, WHITE70, logo

BG = '#F3F6FA'

# The built-in logo (logo_assets.py) is written at start-up. Your own PNGs placed next to main.py, or in an
# 'assets' folder, replace it automatically.
ASSET_MAP = {
    'favicon.png': 'favicon.png',
    'logo.png': 'logo.png',
    'loading-animation.png': 'icons/loading-animation.png',
    'Icon-192.png': 'icons/Icon-192.png',
    'Icon-512.png': 'icons/Icon-512.png',
    'Icon-maskable-192.png': 'icons/Icon-maskable-192.png',
    'Icon-maskable-512.png': 'icons/Icon-maskable-512.png',
    'apple-touch-icon-192.png': 'icons/apple-touch-icon-192.png',
}


def prepare_assets():
    here = os.path.dirname(os.path.abspath(__file__))
    target = os.path.join(tempfile.gettempdir(), 'rescuejah_assets')
    os.makedirs(os.path.join(target, 'icons'), exist_ok=True)
    write_default_assets(target)            # built-in logo, no image upload needed
    nested = os.path.join(here, 'assets')
    if os.path.isdir(nested):
        shutil.copytree(nested, target, dirs_exist_ok=True)
    for flat, dest in ASSET_MAP.items():
        source = os.path.join(here, flat)
        if os.path.isfile(source):
            shutil.copyfile(source, os.path.join(target, dest))
    return target
SPLASH_SECONDS = 1.8   # minimum time the splash stays on screen


def show_splash(page):
    """Branded splash shown right after the app boots (the logo before it comes from assets/icons)."""
    mark = ft.Container(content=logo(120), scale=0.7, opacity=0, animate_scale=700, animate_opacity=700)
    title = ft.Text(settings.app_name, size=28, weight=ft.FontWeight.BOLD, color=WHITE, opacity=0,
                    animate_opacity=900)
    tagline = ft.Text('Your health, delivered.', size=14, color=WHITE70, opacity=0, animate_opacity=1100)
    spinner = ft.ProgressRing(width=24, height=24, stroke_width=3, color=WHITE)
    screen = ft.Container(
        content=ft.Column([mark, title, tagline, ft.Container(height=18), spinner],
                          alignment=ft.MainAxisAlignment.CENTER,
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
        bgcolor=NAVY, alignment=ft.Alignment.CENTER, expand=True, opacity=1, animate_opacity=450)
    page.bgcolor = NAVY
    page.controls.clear()
    page.appbar = None
    page.add(screen)
    page.update()
    time.sleep(0.15)
    mark.opacity, mark.scale, title.opacity, tagline.opacity = 1, 1, 1, 1
    page.update()
    return screen


def hide_splash(page, screen):
    screen.opacity = 0
    page.update()
    time.sleep(0.45)
    page.bgcolor = BG
    page.controls.clear()
    page.update()


def main(page: ft.Page):
    page.title = settings.app_name
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    started = time.time()
    screen = show_splash(page)

    # Start the services while the splash is showing.
    auth = None
    error = None
    try:
        auth = AuthService()
    except Exception as exc:
        error = exc
    time.sleep(max(0, SPLASH_SECONDS - (time.time() - started)))
    hide_splash(page, screen)

    if error:
        page.add(ft.Container(content=ft.Column([
            ft.Icon(ft.Icons.ERROR_OUTLINE, size=48, color=ft.Colors.RED_700),
            ft.Text('RescueJah Pharmacy configuration error', size=22, weight=ft.FontWeight.BOLD),
            ft.Text(str(error)),
            ft.Text('Add the required Supabase URL and anon key to the Render environment settings.'),
        ]), padding=30, alignment=ft.Alignment.CENTER, expand=True))
        return

    pharmacy = PharmacyService(auth.client)
    ai = AIService()

    def logout():
        auth.sign_out()
        login_screen(page, auth, on_login)

    def on_login(profile):
        role = profile.get('role', 'customer')
        if role == 'admin':
            admin_dashboard(page, profile, pharmacy, logout, auth)
        elif role in ('pharmacist', 'staff'):
            pharmacist_dashboard(page, profile, pharmacy, logout, auth)
        else:
            customer_home(page, profile, pharmacy, ai, logout, auth)

    login_screen(page, auth, on_login)


if __name__ == '__main__':
    ft.run(main, assets_dir=prepare_assets(), host='0.0.0.0', port=int(os.getenv('PORT', '8000')))
