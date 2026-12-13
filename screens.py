
from datetime import date

import flet as ft

NAVY = "#102A43"
BLUE = "#1769AA"
BG = "#F3F6FA"
MUTED = ft.Colors.BLUE_GREY_600
WHITE = ft.Colors.WHITE

STATUS_COLORS = {
    "pending": ft.Colors.ORANGE_700,
    "confirmed": ft.Colors.BLUE_700,
    "processing": ft.Colors.INDIGO_600,
    "ready": ft.Colors.PURPLE_600,
    "shipped": ft.Colors.INDIGO_600,
    "delivered": ft.Colors.GREEN_700,
    "cancelled": ft.Colors.RED_700,
    "paid": ft.Colors.GREEN_700,
    "unpaid": ft.Colors.BLUE_GREY_500,
}

# Valid order transitions from the database schema.
NEXT_STATUS = {
    "pending": [
        ("Confirm", "confirmed"),
        ("Cancel", "cancelled"),
    ],
    "confirmed": [
        ("Process", "processing"),
        ("Cancel", "cancelled"),
    ],
    "processing": [
        ("Mark ready", "ready"),
    ],
    "ready": [
        ("Ship order", "shipped"),
    ],
    "shipped": [
        ("Mark delivered", "delivered"),
    ],
}


# ---------------------------------------------------------
# SHARED HELPERS
# ---------------------------------------------------------

_Button = getattr(ft, "Button", None) or ft.ElevatedButton


def notify(page, message, error=False):
    bar = ft.SnackBar(
        content=ft.Text(str(message)),
        bgcolor=(
            ft.Colors.RED_700
            if error
            else ft.Colors.GREEN_700
        ),
    )

    if hasattr(page, "show_dialog"):
        page.show_dialog(bar)
    else:
        page.snack_bar = bar
        bar.open = True
        page.update()


def open_dialog(page, dialog):
    if hasattr(page, "show_dialog"):
        page.show_dialog(dialog)
    else:
        page.dialog = dialog
        dialog.open = True
        page.update()


def close_dialog(page, dialog):
    if hasattr(page, "pop_dialog"):
        page.pop_dialog()
    else:
        dialog.open = False
        page.update()


def primary_button(label, on_click, **kwargs):
    return _Button(
        content=ft.Text(label),
        on_click=on_click,
        **kwargs
    )


def outline_button(label, on_click, **kwargs):
    return ft.OutlinedButton(
        content=ft.Text(label),
        on_click=on_click,
        **kwargs
    )


def text_button(label, on_click, **kwargs):
    return ft.TextButton(
        content=ft.Text(label),
        on_click=on_click,
        **kwargs
    )


def set_label(button, label):
    button.content = ft.Text(label)


def money(value):
    return f"₦{float(value or 0):,.2f}"


def short_id(value):
    return str(value or "")[:8]


def card(content, **kwargs):
    return ft.Container(
        content=content,
        padding=14,
        bgcolor=WHITE,
        border_radius=14,
        **kwargs
    )


def pill(label, color):
    return ft.Container(
        content=ft.Text(
            str(label).capitalize(),
            size=11,
            color=WHITE,
            weight=ft.FontWeight.BOLD,
        ),
        bgcolor=color,
        padding=5,
        border_radius=10,
    )


def heading(label, size=20):
    return ft.Text(
        label,
        size=size,
        weight=ft.FontWeight.BOLD,
        color=NAVY,
    )


def empty_state(icon, message):
    return ft.Container(
        content=ft.Column(
            [
                ft.Icon(
                    icon,
                    size=48,
                    color=ft.Colors.BLUE_GREY_200,
                ),
                ft.Text(
                    message,
                    color=MUTED,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        ),
        padding=30,
        alignment=ft.Alignment.CENTER,
    )


def tab_view(*controls):
    return ft.Column(
        list(controls),
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )


def guarded(page, function):
    def run(e=None):
        try:
            function()
        except Exception as exc:
            notify(page, str(exc), True)

    return run


# ---------------------------------------------------------
# APPLICATION NAVIGATION
# ---------------------------------------------------------

def tabbed_app(page, title, tabs, logout):
    state = {"index": 0}

    body = ft.Container(
        expand=True,
        padding=16,
    )

    bar = ft.Row(spacing=0)

    def draw_bar():
        items = []

        for index, tab in enumerate(tabs):
            active = index == state["index"]

            color = (
                BLUE
                if active
                else ft.Colors.BLUE_GREY_400
            )

            count = (
                tab["badge"]()
                if tab.get("badge")
                else 0
            )

            items.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Icon(
                                tab["icon"],
                                color=color,
                                size=24,
                            ),
                            ft.Text(
                                tab["label"]
                                + (f" ({count})" if count else ""),
                                size=11,
                                color=color,
                                weight=(
                                    ft.FontWeight.BOLD
                                    if active
                                    else ft.FontWeight.NORMAL
                                ),
                            ),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=2,
                    ),
                    expand=True,
                    padding=8,
                    on_click=lambda e, i=index: select(i),
                )
            )

        bar.controls = items

    def refresh_bar():
        draw_bar()
        page.update()

    def select(index):
        if index < 0 or index >= len(tabs):
            return

        state["index"] = index

        body.content = tabs[index]["view"]

        draw_bar()
        page.update()

        loader = tabs[index].get("load")

        if loader:
            loader()

    page.controls.clear()

    page.appbar = ft.AppBar(
        title=ft.Text(
            title,
            weight=ft.FontWeight.BOLD,
            color=WHITE,
        ),
        bgcolor=NAVY,
        actions=[
            ft.IconButton(
                ft.Icons.LOGOUT,
                tooltip="Sign out",
                icon_color=WHITE,
                on_click=lambda e: logout(),
            )
        ],
    )

    page.add(
        ft.Column(
            [
                body,
                ft.Divider(height=1),
                ft.Container(
                    content=bar,
                    bgcolor=WHITE,
                ),
            ],
            expand=True,
            spacing=0,
        )
    )

    select(0)

    return refresh_bar


# ---------------------------------------------------------
# LOGIN AND REGISTRATION
# ---------------------------------------------------------

def login_screen(page, auth, on_login):
    email = ft.TextField(
        label="Email address",
        keyboard_type=ft.KeyboardType.EMAIL,
    )

    password = ft.TextField(
        label="Password",
        password=True,
        can_reveal_password=True,
    )

    full_name = ft.TextField(
        label="Full name",
        visible=False,
    )

    phone = ft.TextField(
        label="Phone number (optional)",
        visible=False,
    )

    status = ft.Text(
        "Sign in to your RescueJah Pharmacy account.",
        color=ft.Colors.BLUE_GREY_700,
    )

    state = {"signup": False}

    def toggle(e=None):
        state["signup"] = not state["signup"]

        full_name.visible = state["signup"]
        phone.visible = state["signup"]

        set_label(
            action,
            "Create account" if state["signup"] else "Sign in",
        )

        set_label(
            switch,
            (
                "Already registered? Sign in"
                if state["signup"]
                else "New customer? Create an account"
            ),
        )

        status.value = (
            "Create your customer account."
            if state["signup"]
            else "Sign in to your account."
        )

        page.update()

    def submit(e=None):
        action.disabled = True

        try:
            if state["signup"]:
                auth.sign_up(
                    email.value or "",
                    password.value or "",
                    full_name.value or "",
                    phone.value or "",
                )

                notify(
                    page,
                    "Account created. Check your email if confirmation is enabled, then sign in.",
                )

                password.value = ""
                toggle()

            else:
                auth.sign_in(
                    email.value or "",
                    password.value or "",
                )

                profile = auth.current_profile()

                if not profile:
                    raise ValueError(
                        "Your pharmacy profile could not be loaded. "
                        "Check your email confirmation and Supabase profile trigger, "
                        "then try signing in again."
                    )

                on_login(profile)

        except Exception as exc:
            notify(page, str(exc), True)

        finally:
            action.disabled = False
            page.update()

    action = primary_button(
        "Sign in",
        submit,
        width=300,
    )

    password.on_submit = submit

    switch = text_button(
        "New customer? Create an account",
        toggle,
    )

    login_card = ft.Container(
        width=420,
        padding=28,
        border_radius=18,
        bgcolor=WHITE,
        content=ft.Column(
            [
                ft.Icon(
                    ft.Icons.LOCAL_PHARMACY,
                    size=54,
                    color=BLUE,
                ),
                ft.Text(
                    "RescueJah Pharmacy",
                    size=26,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),
                status,
                full_name,
                phone,
                email,
                password,
                action,
                switch,
                ft.Text(
                    "Your account is separate from RescueJah Savings.",
                    size=11,
                    color=ft.Colors.BLUE_GREY_500,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        ),
    )

    page.controls.clear()
    page.appbar = None

    page.add(
        ft.Container(
            content=login_card,
            alignment=ft.Alignment.CENTER,
            expand=True,
            padding=20,
        )
    )

    page.update()


# ---------------------------------------------------------
# ORDER CARDS
# ---------------------------------------------------------

def order_card(order, can_update=False, on_status=None):
    items = order.get("pharmacy_order_items") or []

    lines = []

    for item in items:
        product = item.get("pharmacy_products") or {}

        lines.append(
            ft.Text(
                f"{item.get('quantity')} × "
                f"{product.get('name', 'Product')}",
                size=13,
            )
        )

    customer = order.get("customer") or {}

    order_status = order.get("status", "pending")
    payment_status = order.get("payment_status", "unpaid")

    body = [
        ft.Row(
            [
                ft.Text(
                    f"Order #{short_id(order.get('id'))}",
                    weight=ft.FontWeight.BOLD,
                    expand=True,
                ),
                pill(
                    order_status,
                    STATUS_COLORS.get(
                        order_status,
                        ft.Colors.BLUE_GREY_500,
                    ),
                ),
                pill(
                    payment_status,
                    STATUS_COLORS.get(
                        payment_status,
                        ft.Colors.BLUE_GREY_500,
                    ),
                ),
            ],
            spacing=6,
            wrap=True,
        )
    ]

    if customer:
        body.append(
            ft.Text(
                f"{customer.get('full_name') or 'Customer'} · "
                f"{customer.get('phone') or 'No phone'}",
                size=12,
                color=MUTED,
            )
        )

    body.extend(lines)

    body.extend(
        [
            ft.Text(
                f"{money(order.get('total_amount'))} · "
                f"{str(order.get('created_at') or '')[:10]}",
                weight=ft.FontWeight.BOLD,
                color=BLUE,
            ),
            ft.Text(
                order.get("delivery_address") or "",
                size=12,
                color=MUTED,
            ),
        ]
    )

    if can_update and on_status and NEXT_STATUS.get(order_status):
        buttons = []

        for label, next_status in NEXT_STATUS[order_status]:
            button = (
                outline_button
                if next_status == "cancelled"
                else primary_button
            )

            buttons.append(
                button(
                    label,
                    lambda e, oid=order["id"], status=next_status:
                        on_status(oid, status),
                )
            )

        body.append(
            ft.Row(
                buttons,
                wrap=True,
                spacing=8,
            )
        )

    return card(
        ft.Column(
            body,
            spacing=6,
        )
    )


# ---------------------------------------------------------
# ADMIN / STAFF ORDER MANAGEMENT
# ---------------------------------------------------------

def orders_panel(page, pharmacy, can_update):
    listing = ft.Column(spacing=10)

    def load(e=None):
        try:
            orders = pharmacy.all_orders()

            listing.controls = (
                [
                    order_card(
                        order,
                        can_update,
                        change,
                    )
                    for order in orders
                ]
                or [
                    empty_state(
                        ft.Icons.RECEIPT_LONG,
                        "No orders yet.",
                    )
                ]
            )

            page.update()

        except Exception as exc:
            notify(page, str(exc), True)

    def change(order_id, status):
        try:
            pharmacy.update_order_status(
                order_id,
                status,
            )

            notify(
                page,
                f"Order marked {status}.",
            )

            load()

        except Exception as exc:
            notify(page, str(exc), True)

    view = tab_view(
        ft.Row(
            [
                heading("Orders"),
                ft.IconButton(
                    ft.Icons.REFRESH,
                    on_click=load,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        listing,
    )

    return view, load


# ---------------------------------------------------------
# PHARMACIST DASHBOARD
# ---------------------------------------------------------

def pharmacist_dashboard(page, user, pharmacy, logout):
    queue = ft.Column(spacing=10)

    def refresh(e=None):
        try:
            queue.controls.clear()

            prescriptions = pharmacy.pharmacist_queue()

            for item in prescriptions:
                queue.controls.append(
                    rx_card(item)
                )

            if not queue.controls:
                queue.controls.append(
                    empty_state(
                        ft.Icons.TASK_ALT,
                        "No pending prescriptions.",
                    )
                )

            page.update()

        except Exception as exc:
            notify(page, str(exc), True)

    def rx_card(item):
        customer = item.get("pharmacy_profiles") or {}

        note = ft.TextField(
            label="Review note (optional)",
            dense=True,
        )

        doc_slot = ft.Row()

        def open_doc(e=None):
            try:
                url = pharmacy.prescription_signed_url(
                    item.get("private_object_path") or ""
                )

                if not url:
                    raise ValueError(
                        "Could not create a secure link for this document."
                    )

                doc_slot.controls = [
                    ft.TextButton(
                        content=ft.Text(
                            "Open document (link valid 5 minutes)"
                        ),
                        url=url,
                    )
                ]

                page.update()

            except Exception as exc:
                notify(page, str(exc), True)

        def review(status):
            try:
                pharmacy.review_prescription(
                    item["id"],
                    user["id"],
                    status,
                    note.value or "",
                )

                notify(
                    page,
                    f"Prescription {status}.",
                )

                refresh()

            except Exception as exc:
                notify(page, str(exc), True)

        return card(
            ft.Column(
                [
                    ft.Text(
                        f"Prescription #{short_id(item.get('id'))}",
                        weight=ft.FontWeight.BOLD,
                    ),
                    ft.Text(
                        f"{customer.get('full_name') or 'Customer'} · "
                        f"{customer.get('phone') or 'No phone'}",
                        size=12,
                        color=MUTED,
                    ),
                    ft.Text(
                        str(item.get("created_at") or "")[:10],
                        size=12,
                        color=MUTED,
                    ),
                    doc_slot,
                    outline_button(
                        "View document",
                        open_doc,
                    ),
                    note,
                    ft.Row(
                        [
                            primary_button(
                                "Approve",
                                lambda e: review("approved"),
                            ),
                            outline_button(
                                "Reject",
                                lambda e: review("rejected"),
                            ),
                        ],
                        spacing=8,
                    ),
                ],
                spacing=6,
            )
        )

    queue_view = tab_view(
        ft.Row(
            [
                heading("Prescription queue"),
                ft.IconButton(
                    ft.Icons.REFRESH,
                    on_click=refresh,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        ),
        ft.Text(
            "Only verified, licensed pharmacists should approve "
            "or reject prescriptions.",
            size=12,
            color=MUTED,
        ),
        queue,
    )

    orders_view, load_orders = orders_panel(
        page,
        pharmacy,
        can_update=True,
    )

    tabs = [
        {
            "label": "Prescriptions",
            "icon": ft.Icons.ASSIGNMENT,
            "view": queue_view,
            "load": refresh,
        },
        {
            "label": "Orders",
            "icon": ft.Icons.RECEIPT_LONG,
            "view": orders_view,
            "load": load_orders,
        },
    ]

    tabbed_app(
        page,
        "Pharmacist workspace",
        tabs,
        logout,
    )
