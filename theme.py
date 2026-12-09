import flet as ft

def build_theme():
    return ft.Theme(
        color_scheme=ft.ColorScheme(
            primary=ft.Colors.BLUE_800,
            secondary=ft.Colors.TEAL_600,
            surface=ft.Colors.WHITE,
        )
    )
