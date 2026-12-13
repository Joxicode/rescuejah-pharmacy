"""Entry points used by main.py. Customer and admin apps live in their own modules."""
import flet as ft

from admin_screens import admin_dashboard  # noqa: F401  (re-exported)
from client_screens import customer_home  # noqa: F401  (re-exported)
from ui import (BLUE, MUTED, NAVY, WHITE, build_shell, card, empty_state, fmt_dt, heading, notify,  # noqa: F401
                outline_button, primary_button, set_label, short_id, tab_view, text_button)


# ---------------------------------------------------------------- login
def login_screen(page, auth, on_login):
    email = ft.TextField(label='Email address', keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(label='Password', password=True, can_reveal_password=True)
    full_name = ft.TextField(label='Full name', visible=False)
    phone = ft.TextField(label='Phone number (optional)', visible=False)
    status = ft.Text('Sign in to your RescueJah Pharmacy account.', color=ft.Colors.BLUE_GREY_700)
    state = {'signup': False}

    def toggle(e):
        state['signup'] = not state['signup']
        full_name.visible = phone.visible = state['signup']
        set_label(action, 'Create account' if state['signup'] else 'Sign in')
        set_label(switch, 'Already registered? Sign in' if state['signup'] else 'New customer? Create an account')
        status.value = 'Create your customer account.' if state['signup'] else 'Sign in to your account.'
        page.update()

    def submit(e):
        try:
            if state['signup']:
                auth.sign_up(email.value or '', password.value or '', full_name.value or '', phone.value or '')
                notify(page, 'Account created. Check your email if confirmation is enabled, then sign in.')
                toggle(None)
            else:
                auth.sign_in(email.value or '', password.value or '')
                profile = auth.current_profile()
                if not profile:
                    raise ValueError('Your pharmacy profile is still being created. Wait briefly and sign in again.')
                on_login(profile)
        except Exception as ex:
            notify(page, str(ex), True)

    action = primary_button('Sign in', submit, width=300)
    password.on_submit = submit
    switch = text_button('New customer? Create an account', toggle)
    box = ft.Container(
        width=420, padding=28, border_radius=18, bgcolor=WHITE,
        content=ft.Column([
            ft.Icon(ft.Icons.LOCAL_PHARMACY, size=54, color=BLUE),
            ft.Text('RescueJah Pharmacy', size=26, weight=ft.FontWeight.BOLD, color=NAVY),
            status, full_name, phone, email, password, action, switch,
            ft.Text('Your account is separate from RescueJah Savings.', size=11, color=ft.Colors.BLUE_GREY_500),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=14, scroll=ft.ScrollMode.AUTO),
    )
    page.controls.clear()
    page.appbar = None
    page.add(ft.Container(content=box, alignment=ft.Alignment.CENTER, expand=True, padding=20))
    page.update()


# ---------------------------------------------------------------- pharmacist / staff
def pharmacist_dashboard(page, user, pharmacy, logout, auth=None):
    from admin_screens import NEXT_STATUS
    queue = ft.Column(spacing=10)
    orders = ft.Column(spacing=10)

    def rx_card(item):
        customer = item.get('pharmacy_profiles') or {}
        note = ft.TextField(label='Review note (optional)', dense=True)
        doc_slot = ft.Row()

        def open_doc(e):
            try:
                url = pharmacy.prescription_signed_url(item.get('private_object_path') or '')
                if not url:
                    raise ValueError('Could not create a secure link for this document.')
                doc_slot.controls = [ft.TextButton(content=ft.Text('Open document (link valid 5 min)'), url=url)]
                page.update()
            except Exception as ex:
                notify(page, ex, True)

        def review(status):
            try:
                pharmacy.review_prescription(item['id'], user['id'], status, note.value or '')
                notify(page, f'Prescription {status}.')
                refresh()
            except Exception as ex:
                notify(page, ex, True)

        return card(ft.Column([
            ft.Text(f"Prescription #{short_id(item['id'])}", weight=ft.FontWeight.BOLD),
            ft.Text(f"{customer.get('full_name') or 'Customer'} · {customer.get('phone') or 'no phone'}",
                    size=12, color=MUTED),
            ft.Text(fmt_dt(item.get('created_at')), size=12, color=MUTED),
            doc_slot, outline_button('View document', open_doc), note,
            ft.Row([primary_button('Approve', lambda e: review('approved')),
                    outline_button('Reject', lambda e: review('rejected'))], spacing=8),
        ], spacing=6))

    def refresh(e=None):
        try:
            queue.controls = [rx_card(i) for i in pharmacy.pharmacist_queue()] or \
                             [empty_state(ft.Icons.TASK_ALT, 'No pending prescriptions.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    def change_status(order_id, status):
        try:
            pharmacy.update_order_status(order_id, status)
            notify(page, f'Order marked {status}.')
            load_orders()
        except Exception as ex:
            notify(page, ex, True)

    def load_orders(e=None):
        try:
            from ui import order_card
            rows = []
            for o in pharmacy.all_orders():
                if o.get('status') in ('delivered', 'cancelled'):
                    continue
                acts = [(primary_button if nxt != 'cancelled' else outline_button)(
                    label, lambda e, oid=o['id'], s=nxt: change_status(oid, s))
                    for label, nxt in NEXT_STATUS.get(o.get('status'), [])]
                rows.append(order_card(o, acts))
            orders.controls = rows or [empty_state(ft.Icons.RECEIPT_LONG, 'No active orders.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    queue_view = tab_view(
        ft.Row([heading('Prescription queue'), ft.IconButton(ft.Icons.REFRESH, on_click=refresh)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ft.Text('Only verified, licensed pharmacists should approve or reject prescriptions.', size=12, color=MUTED),
        queue)
    orders_view = tab_view(
        ft.Row([heading('Orders'), ft.IconButton(ft.Icons.REFRESH, on_click=load_orders)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN), orders)
    shell = build_shell(page, 'Pharmacist workspace', [
        {'label': 'Prescriptions', 'icon': ft.Icons.ASSIGNMENT, 'view': queue_view, 'load': refresh},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders},
    ], logout, show_logout=True)
    shell.select(0)
