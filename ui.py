"""Shared UI helpers: styling, buttons, dialogs, chips, chat bubbles and the app shell
(top header with icons, scrolling body, bottom menu, sub-pages)."""
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import flet as ft

from config import settings

NAVY = '#102A43'
BLUE = '#1769AA'
BG = '#F3F6FA'
MUTED = ft.Colors.BLUE_GREY_600
WHITE = ft.Colors.WHITE
RED = ft.Colors.RED_700
# Flet 0.x calls it WHITE70, Flet 1.x WHITE_70; fall back to a hex value if neither exists.
WHITE70 = getattr(ft.Colors, 'WHITE_70', None) or getattr(ft.Colors, 'WHITE70', None) or '#B3FFFFFF'

STATUS_COLORS = {
    'pending': ft.Colors.ORANGE_700, 'confirmed': ft.Colors.BLUE_700,
    'dispatched': ft.Colors.INDIGO_600, 'delivered': ft.Colors.GREEN_700,
    'cancelled': ft.Colors.RED_700, 'paid': ft.Colors.GREEN_700,
    'unpaid': ft.Colors.BLUE_GREY_500, 'verifying': ft.Colors.ORANGE_700,
    'rejected': ft.Colors.RED_700, 'approved': ft.Colors.GREEN_700,
    'requested': ft.Colors.ORANGE_700, 'processing': ft.Colors.BLUE_700,
    'ready': ft.Colors.TEAL_700, 'completed': ft.Colors.GREEN_700, 'shipped': ft.Colors.INDIGO_600,
}


# ---------------------------------------------------------------- compat helpers
def friendly(message):
    """Turn raw database errors into something a person can act on."""
    text = str(message)
    if 'Could not find the table' in text or 'PGRST205' in text or 'does not exist' in text:
        table = re.search(r"public\.(\w+)", text)
        return ('Database setup is missing' + (f' for {table.group(1)}' if table else '')
                + '. Run the latest SQL migrations in Supabase.')
    if 'permission denied' in text.lower() or '42501' in text:
        return 'The database refused this action. Run the latest SQL migrations in Supabase.'
    return text


def notify(page, message, error=False):
    message = friendly(message) if error else message
    bar = ft.SnackBar(content=ft.Text(str(message)), bgcolor=RED if error else ft.Colors.GREEN_700)
    if hasattr(page, 'show_dialog'):          # Flet 1.x
        page.show_dialog(bar)
    else:                                      # Flet 0.x
        page.snack_bar = bar
        bar.open = True
        page.update()


def open_dialog(page, dlg):
    if hasattr(page, 'show_dialog'):
        page.show_dialog(dlg)
    else:
        page.dialog = dlg
        dlg.open = True
        page.update()


def close_dialog(page, dlg):
    if hasattr(page, 'pop_dialog'):
        page.pop_dialog()
    else:
        dlg.open = False
        page.update()


_Button = getattr(ft, 'Button', None) or ft.ElevatedButton


def primary_button(label, on_click, **kw):
    return _Button(content=ft.Text(label), on_click=on_click, **kw)


def outline_button(label, on_click, **kw):
    return ft.OutlinedButton(content=ft.Text(label), on_click=on_click, **kw)


def text_button(label, on_click, **kw):
    return ft.TextButton(content=ft.Text(label), on_click=on_click, **kw)


def set_label(button, label):
    button.content = ft.Text(label)


def confirm_dialog(page, title, text, on_yes, yes_label='Yes'):
    def yes(e):
        close_dialog(page, dlg)
        on_yes()

    dlg = ft.AlertDialog(
        modal=True, title=ft.Text(title), content=ft.Text(text),
        actions=[text_button('No', lambda e: close_dialog(page, dlg)), primary_button(yes_label, yes)])
    open_dialog(page, dlg)


# ---------------------------------------------------------------- formatting
def money(x):
    try:
        return f"₦{float(x or 0):,.2f}"
    except (TypeError, ValueError):
        return '₦0.00'


def short_id(x):
    return str(x or '')[:8]


def fmt_dt(s):
    s = str(s or '')
    return f"{s[:10]} {s[11:16]}".strip()


def fmt_time(s):
    return str(s or '')[:5]


# ---------------------------------------------------------------- time helpers (reminders)
def local_now():
    """Current time in the configured time zone (default Africa/Lagos)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(settings.timezone))
    except Exception:
        return datetime.now(timezone(timedelta(hours=1)))   # Lagos is UTC+1, no daylight saving


def parse_hhmm(value):
    hour, minute = str(value)[:5].split(':')
    return int(hour), int(minute)


def fmt12(value):
    hour, minute = parse_hhmm(value)
    return f"{(hour % 12) or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"


def scheduled_today(value, now):
    hour, minute = parse_hhmm(value)
    return now.replace(hour=hour, minute=minute, second=0, microsecond=0)


def next_fire(value, now):
    when = scheduled_today(value, now)
    return when if when > now else when + timedelta(days=1)


def human_delta(delta):
    minutes = max(int(delta.total_seconds() // 60), 0)
    if minutes < 1:
        return 'less than a minute'
    if minutes < 60:
        return f'{minutes} min'
    hours, rest = divmod(minutes, 60)
    return f'{hours}h {rest}m' if rest else f'{hours}h'


# ---------------------------------------------------------------- building blocks
def card(content, **kw):
    return ft.Container(content=content, padding=14, bgcolor=WHITE, border_radius=14, **kw)


def pill(text, color):
    return ft.Container(
        content=ft.Text(str(text).capitalize(), size=11, color=WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=color, padding=5, border_radius=10)


def heading(text, size=20):
    return ft.Text(text, size=size, weight=ft.FontWeight.BOLD, color=NAVY)


def empty_state(icon, text):
    return ft.Container(
        content=ft.Column([ft.Icon(icon, size=48, color=ft.Colors.BLUE_GREY_200),
                           ft.Text(text, color=MUTED, text_align=ft.TextAlign.CENTER)],
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        padding=30, alignment=ft.Alignment.CENTER)


def tab_view(*controls):
    return ft.Column(list(controls), spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)


def logo(size=72):
    """RescueJah Pharmacy mark drawn with Flet controls (matches assets/logo.png)."""
    disc = size * 0.62
    arm, thick = disc * 0.6, disc * 0.17
    plus = ft.Stack([
        ft.Container(width=arm, height=thick, bgcolor=WHITE, border_radius=thick / 2,
                     left=(disc - arm) / 2, top=(disc - thick) / 2),
        ft.Container(width=thick, height=arm, bgcolor=WHITE, border_radius=thick / 2,
                     left=(disc - thick) / 2, top=(disc - arm) / 2),
    ], width=disc, height=disc)
    return ft.Container(
        width=size, height=size, bgcolor=NAVY, border_radius=size * 0.22, alignment=ft.Alignment.CENTER,
        content=ft.Container(width=disc, height=disc, bgcolor=BLUE, border_radius=disc / 2,
                             alignment=ft.Alignment.CENTER, content=plus))


def stat_card(label, value, icon, color, width=155):
    return ft.Container(
        width=width, padding=14, bgcolor=WHITE, border_radius=14,
        content=ft.Column([ft.Icon(icon, color=color, size=26),
                           ft.Text(str(value), size=21, weight=ft.FontWeight.BOLD, color=NAVY),
                           ft.Text(label, size=12, color=MUTED)], spacing=4))


def menu_tile(icon, title, subtitle, on_click, color=BLUE):
    return ft.Container(
        content=ft.Row([
            ft.Container(ft.Icon(icon, color=color, size=24), bgcolor='#E3F0FA', border_radius=12, padding=10),
            ft.Column([ft.Text(title, weight=ft.FontWeight.BOLD),
                       ft.Text(subtitle, size=12, color=MUTED)], expand=True, spacing=2),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.BLUE_GREY_300),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
        padding=12, bgcolor=WHITE, border_radius=14, on_click=on_click)


def order_card(o, actions=None, payment_label=None):
    items = o.get('pharmacy_order_items') or []
    lines = [ft.Text(f"{i.get('quantity')} × {(i.get('pharmacy_products') or {}).get('name', 'Product')}", size=13)
             for i in items]
    cust = o.get('customer') or {}
    pay = payment_label or o.get('payment_status', 'unpaid')
    body = [ft.Row([
        ft.Text(f"Order #{short_id(o['id'])}", weight=ft.FontWeight.BOLD, expand=True),
        pill(o.get('status', 'pending'), STATUS_COLORS.get(o.get('status'), ft.Colors.BLUE_GREY_500)),
        pill(pay, STATUS_COLORS.get(pay, ft.Colors.BLUE_GREY_500)),
    ], spacing=6)]
    if cust:
        body.append(ft.Text(f"{cust.get('full_name') or 'Customer'} · {cust.get('phone') or 'no phone'}",
                            size=12, color=MUTED))
    body += lines + [
        ft.Text(f"{money(o.get('total_amount'))} · {fmt_dt(o.get('created_at'))}",
                weight=ft.FontWeight.BOLD, color=BLUE),
        ft.Text(o.get('delivery_address') or '', size=12, color=MUTED),
    ]
    if actions:
        body.append(ft.Row(actions, wrap=True, spacing=8))
    return card(ft.Column(body, spacing=6))


def bubble(text, mine, when=''):
    width = max(90, min(270, 9 * len(text) + 36))
    return ft.Row([ft.Container(
        content=ft.Column([
            ft.Text(text, color=WHITE if mine else NAVY, selectable=True),
            ft.Text(when, size=10, color=WHITE70 if mine else ft.Colors.BLUE_GREY_400),
        ], spacing=2, tight=True),
        bgcolor=BLUE if mine else WHITE, padding=10, border_radius=14, width=width)],
        alignment=ft.MainAxisAlignment.END if mine else ft.MainAxisAlignment.START)


class ChipBar:
    """Row of pill-shaped tabs used for sub-navigation inside a tab."""

    def __init__(self, page, labels, on_select, selected=0):
        self.page = page
        self.labels = list(labels)
        self.on_select = on_select
        self.index = selected
        self.control = ft.Row(spacing=8, scroll=ft.ScrollMode.AUTO)
        self._draw()

    def _draw(self):
        self.control.controls = [
            ft.Container(
                ft.Text(label, size=13, weight=ft.FontWeight.BOLD,
                        color=WHITE if i == self.index else NAVY),
                bgcolor=BLUE if i == self.index else WHITE, padding=10, border_radius=20,
                on_click=lambda e, i=i: self.pick(i))
            for i, label in enumerate(self.labels)]

    def set_labels(self, labels):
        self.labels = list(labels)
        self._draw()

    def pick(self, i):
        self.index = i
        self._draw()
        self.page.update()
        self.on_select(i)


def guarded(page, fn):
    def run(e=None):
        try:
            fn()
        except Exception as ex:
            notify(page, ex, True)
    return run


# ---------------------------------------------------------------- shell
def _badge_icon(icon, tooltip, on_click):
    text = ft.Text('', size=10, color=WHITE, weight=ft.FontWeight.BOLD)
    badge = ft.Container(text, bgcolor=RED, border_radius=9, padding=3, right=2, top=2, visible=False)
    button = ft.IconButton(icon, icon_color=WHITE, tooltip=tooltip, on_click=on_click)

    def set_count(n):
        badge.visible = bool(n)
        text.value = '99+' if (n or 0) > 99 else str(n or '')

    return ft.Stack([button, badge], width=48, height=48), set_count


def build_shell(page, title, tabs, logout, actions=None, show_logout=False, after_nav=None):
    """tabs: [{'label','icon','view','load'?,'badge'?}]
    actions: [{'key','icon','tooltip','on_click'}] shown in the top header with optional count badges.
    Returns an object with open_page, close_page, select, set_badge, refresh_bar."""
    state = {'i': 0, 'sub': False}
    body = ft.Container(expand=True, padding=14)
    bar = ft.Row(spacing=0)
    setters = {}
    header = []
    for a in actions or []:
        control, setter = _badge_icon(a['icon'], a['tooltip'], a['on_click'])
        header.append(control)
        setters[a['key']] = setter
    if show_logout:
        header.append(ft.IconButton(ft.Icons.LOGOUT, tooltip='Sign out', icon_color=WHITE,
                                    on_click=lambda e: logout()))

    def nav_done():
        if after_nav:
            after_nav()

    def draw_bar():
        items = []
        for i, t in enumerate(tabs):
            active = i == state['i']
            color = BLUE if active else ft.Colors.BLUE_GREY_400
            n = t['badge']() if t.get('badge') else 0
            items.append(ft.Container(
                content=ft.Column([
                    ft.Icon(t['icon'], color=color, size=24),
                    ft.Text(t['label'] + (f' ({n})' if n else ''), size=11, color=color,
                            weight=ft.FontWeight.BOLD if active else ft.FontWeight.NORMAL),
                ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2),
                expand=True, padding=8, on_click=lambda e, i=i: select(i)))
        bar.controls = items

    def refresh_bar():
        draw_bar()
        page.update()

    def select(i):
        state['i'] = i
        state['sub'] = False
        body.content = tabs[i]['view']
        draw_bar()
        page.update()
        if tabs[i].get('load'):
            tabs[i]['load']()
        nav_done()

    def close_page(e=None):
        state['sub'] = False
        body.content = tabs[state['i']]['view']
        draw_bar()
        page.update()
        if tabs[state['i']].get('load'):
            tabs[state['i']]['load']()
        nav_done()

    def open_page(page_title, view, load=None):
        state['sub'] = True
        body.content = ft.Column([
            ft.Row([ft.IconButton(ft.Icons.ARROW_BACK, icon_color=NAVY, on_click=close_page),
                    heading(page_title)], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=4),
            view], expand=True, spacing=6)
        page.update()
        if load:
            load()
        nav_done()

    def set_badge(key, n):
        if key in setters:
            setters[key](n)

    page.controls.clear()
    page.appbar = ft.AppBar(
        title=ft.Text(title, weight=ft.FontWeight.BOLD, color=WHITE, size=18),
        bgcolor=NAVY, actions=header)
    page.add(ft.Column([body, ft.Divider(height=1), ft.Container(content=bar, bgcolor=WHITE)],
                       expand=True, spacing=0))
    api = SimpleNamespace(open_page=open_page, close_page=close_page, select=select,
                          set_badge=set_badge, refresh_bar=refresh_bar,
                          in_subpage=lambda: state['sub'])
    return api  # caller runs api.select(0) once its own references to the shell are set
