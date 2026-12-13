
import flet as ft

from ui import (
    BLUE, MUTED, NAVY, WHITE, STATUS_COLORS,
    ChipBar, bubble, build_shell, card, close_dialog,
    empty_state, fmt_dt, heading, menu_tile, money,
    notify, open_dialog, order_card, outline_button,
    pill, primary_button, short_id, stat_card,
    tab_view, text_button
)


NEXT_STATUS = {
    "pending": [
        ("Confirm", "confirmed"),
        ("Cancel", "cancelled"),
    ],
    "confirmed": [
        ("Start processing", "processing"),
        ("Cancel", "cancelled"),
    ],
    "processing": [
        ("Mark ready", "ready"),
    ],
    "ready": [
        ("Dispatch", "shipped"),
    ],
    "shipped": [
        ("Mark delivered", "delivered"),
    ],
}

CLOSED = ("delivered", "cancelled")


def admin_dashboard(page, user, pharmacy, logout, auth=None):

    uid = user["id"]
    S = {}

    # =====================================================
    # GENERAL HELPERS
    # =====================================================

    def shell():
        return S["shell"]

    def guard(fn):
        def run(e=None):
            try:
                return fn(e)
            except Exception as ex:
                notify(page, str(ex), True)
        return run

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    def safe_money(value):
        try:
            return money(value or 0)
        except Exception:
            return money(0)

    def safe_short_id(value):
        try:
            return short_id(value or "")
        except Exception:
            return str(value or "")[:8]

    def load_counts():
        try:
            shell().set_badge(
                "support",
                pharmacy.unread_support_admin()
            )
            page.update()
        except Exception:
            pass

    # =====================================================
    # DASHBOARD
    # =====================================================

    dash = ft.Column(
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )

    orders_bar = None

    def go_orders(index=0):
        shell().select(1)

        if orders_bar:
            orders_bar.pick(index)

    def open_inbox():
        shell().open_page(
            "Support inbox",
            inbox_view,
            load_inbox
        )

    @guard
    def load_dashboard(e=None):

        data = pharmacy.admin_summary()

        # Defensive defaults in case an optional metric is absent.
        data = {
            "orders": data.get("orders", 0),
            "pending": data.get("pending", 0),
            "revenue": data.get("revenue", 0),
            "customers": data.get("customers", 0),
            "pending_payments": data.get("pending_payments", 0),
            "unread_support": data.get("unread_support", 0),
            "low_stock": data.get("low_stock", 0),
        }

        payment_stat = stat_card(
            "Payments to confirm",
            data["pending_payments"],
            ft.Icons.PAYMENTS,
            ft.Colors.ORANGE_700
        )
        payment_stat.on_click = lambda e: go_orders(1)

        support_stat = stat_card(
            "Unread messages",
            data["unread_support"],
            ft.Icons.SUPPORT_AGENT,
            ft.Colors.PURPLE_600
        )
        support_stat.on_click = lambda e: open_inbox()

        recent_orders = [
            order_card(order)
            for order in pharmacy.all_orders(limit=5)
        ]

        first_name = (
            user.get("full_name") or "Admin"
        ).split(" ")[0]

        dash.controls = [
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text(
                            "Business overview",
                            size=20,
                            weight=ft.FontWeight.BOLD,
                            color=WHITE
                        ),
                        ft.Text(
                            f"Welcome back, {first_name}",
                            color=ft.Colors.WHITE70
                        ),
                    ],
                    spacing=4
                ),
                bgcolor=NAVY,
                padding=20,
                border_radius=18
            ),

            ft.Row(
                [
                    stat_card(
                        "Total orders",
                        data["orders"],
                        ft.Icons.RECEIPT_LONG,
                        BLUE
                    ),
                    stat_card(
                        "Pending orders",
                        data["pending"],
                        ft.Icons.PENDING_ACTIONS,
                        ft.Colors.ORANGE_700
                    ),
                    stat_card(
                        "Paid revenue",
                        safe_money(data["revenue"]),
                        ft.Icons.ACCOUNT_BALANCE_WALLET,
                        ft.Colors.GREEN_700
                    ),
                    stat_card(
                        "Customers",
                        data["customers"],
                        ft.Icons.PEOPLE,
                        BLUE
                    ),
                    payment_stat,
                    support_stat,
                    stat_card(
                        "Low-stock items",
                        data["low_stock"],
                        ft.Icons.WARNING_AMBER,
                        ft.Colors.RED_700
                    ),
                ],
                wrap=True,
                spacing=12,
                run_spacing=12
            ),

            ft.Row(
                [
                    heading("Recent orders", 16),
                    text_button(
                        "See all",
                        lambda e: go_orders(0)
                    )
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN
            ),

            *(
                recent_orders or [
                    empty_state(
                        ft.Icons.RECEIPT_LONG,
                        "No orders yet."
                    )
                ]
            )
        ]

        page.update()
        load_counts()

    # =====================================================
    # ORDERS AND PAYMENTS
    # =====================================================

    orders_list = ft.Column(spacing=10)
    payments_list = ft.Column(spacing=10)

    def change_status(order_id, status):

        try:
            pharmacy.update_order_status(
                order_id,
                status
            )

            notify(
                page,
                f"Order marked {status.replace('_', ' ')}."
            )

            load_orders()

        except Exception as ex:
            notify(page, str(ex), True)

    def status_buttons(order):

        buttons = []

        for label, next_status in NEXT_STATUS.get(
            order.get("status"), []
        ):

            action = (
                primary_button
                if next_status != "cancelled"
                else outline_button
            )

            buttons.append(
                action(
                    label,
                    lambda e,
                    oid=order["id"],
                    status=next_status:
                    change_status(oid, status)
                )
            )

        return buttons

    @guard
    def load_orders(e=None):

        orders = pharmacy.all_orders()

        rows = [
            order_card(
                order,
                status_buttons(order)
            )
            for order in orders
            if order.get("status") not in CLOSED
        ]

        orders_list.controls = rows or [
            empty_state(
                ft.Icons.RECEIPT_LONG,
                "No active orders."
            )
        ]

        page.update()

    def review_payment(payment, confirm, note=""):

        try:
            pharmacy.review_payment(
                payment["id"],
                confirm,
                note
            )

            notify(
                page,
                "Payment confirmed."
                if confirm
                else "Payment rejected."
            )

            load_payments()
            load_counts()

        except Exception as ex:
            notify(page, str(ex), True)

    def reject_payment_dialog(payment):

        reason = ft.TextField(
            label="Reason shown to customer",
            multiline=True,
            min_lines=2
        )

        def reject(e):
            close_dialog(page, dialog)

            review_payment(
                payment,
                False,
                reason.value or ""
            )

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Reject payment"),
            content=ft.Column(
                [reason],
                tight=True,
                width=320
            ),
            actions=[
                text_button(
                    "Cancel",
                    lambda e: close_dialog(page, dialog)
                ),
                primary_button(
                    "Reject",
                    reject
                )
            ]
        )

        open_dialog(page, dialog)

    def payment_card(payment, with_actions=True):

        customer = payment.get("customer") or {}
        order = payment.get("pharmacy_orders") or {}

        pending = payment.get("status") == "pending"

        order_id = (
            payment.get("order_id")
            or order.get("id")
            or ""
        )

        amount = (
            payment.get("amount")
            or order.get("total_amount")
            or 0
        )

        status = payment.get("status") or "unknown"

        status_key = {
            "pending": "verifying"
        }.get(status, status)

        body = [
            ft.Row(
                [
                    ft.Text(
                        safe_money(amount),
                        weight=ft.FontWeight.BOLD,
                        size=16,
                        expand=True
                    ),
                    pill(
                        status.replace("_", " ").title(),
                        STATUS_COLORS.get(status_key, BLUE)
                    )
                ]
            ),

            ft.Text(
                f"{customer.get('full_name') or 'Customer'}"
                f" · {customer.get('phone') or 'No phone'}",
                size=12,
                color=MUTED
            ),

            ft.Text(
                f"Order #{safe_short_id(order_id)}"
                f" · Narration RJ-{safe_short_id(order_id).upper()}",
                size=12
            ),

            ft.Text(
                f"Paid from: {payment.get('payer_name') or '-'}"
                + (
                    f" · Ref: {payment.get('reference')}"
                    if payment.get("reference")
                    else ""
                ),
                size=12
            ),

            ft.Text(
                fmt_dt(payment.get("created_at")),
                size=11,
                color=MUTED
            ),

            ft.Text(
                f"Note: {payment.get('admin_note')}",
                size=12,
                color=MUTED,
                visible=bool(payment.get("admin_note"))
            )
        ]

        if pending and with_actions:

            body.append(
                ft.Row(
                    [
                        primary_button(
                            "Confirm payment",
                            lambda e, p=payment:
                            review_payment(p, True)
                        ),
                        outline_button(
                            "Reject",
                            lambda e, p=payment:
                            reject_payment_dialog(p)
                        )
                    ],
                    wrap=True,
                    spacing=8
                )
            )

        return card(
            ft.Column(body, spacing=4)
        )

    @guard
    def load_payments(e=None):

        payments = pharmacy.all_payments()

        payments.sort(
            key=lambda p: p.get("status") != "pending"
        )

        payments_list.controls = [
            payment_card(payment)
            for payment in payments
        ] or [
            empty_state(
                ft.Icons.PAYMENTS,
                "No payments submitted yet."
            )
        ]

        page.update()

    orders_body = ft.Container(
        content=tab_view(orders_list),
        expand=True
    )

    def show_orders(index):

        orders_body.content = (
            tab_view(orders_list)
            if index == 0
            else tab_view(payments_list)
        )

        page.update()

        if index == 0:
            load_orders()
        else:
            load_payments()

    orders_bar = ChipBar(
        page,
        ["Active orders", "Payments"],
        show_orders
    )

    orders_view = ft.Column(
        [
            orders_bar.control,
            orders_body
        ],
        expand=True,
        spacing=10
    )

    def load_orders_tab():
        show_orders(orders_bar.index)

    # =====================================================
    # PRODUCTS
    # =====================================================

    products_col = ft.Column(spacing=10)

    cache = {"products": []}

    product_search = ft.TextField(
        hint_text="Search products",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=12,
        on_change=lambda e: render_products()
    )

    def product_dialog(product=None):

        name = ft.TextField(
            label="Product name",
            value=(product or {}).get("name", "")
        )

        description = ft.TextField(
            label="Description",
            value=(product or {}).get("description") or "",
            multiline=True,
            min_lines=2
        )

        price = ft.TextField(
            label="Price (₦)",
            value=str(product.get("price") or "")
            if product else "",
            keyboard_type=ft.KeyboardType.NUMBER
        )

        stock = ft.TextField(
            label="Stock quantity",
            value=str(product.get("stock_quantity") or 0)
            if product else "0",
            keyboard_type=ft.KeyboardType.NUMBER
        )

        prescription = ft.Switch(
            label="Requires prescription",
            value=bool(
                product and product.get("requires_prescription")
            )
        )

        active = ft.Switch(
            label="Active (visible to customers)",
            value=True if not product
            else bool(product.get("is_active"))
        )

        error = ft.Text(
            "",
            color=ft.Colors.RED_700,
            size=12
        )

        def save(e):

            try:
                pharmacy.save_product(
                    {
                        "name": name.value,
                        "description": description.value,
                        "price": price.value,
                        "stock_quantity": stock.value,
                        "requires_prescription": prescription.value,
                        "is_active": active.value
                    },
                    product.get("id") if product else None
                )

                close_dialog(page, dialog)
                notify(page, "Product saved.")
                load_products()

            except Exception as ex:
                error.value = str(ex)
                page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                "Edit product" if product else "Add product"
            ),
            content=ft.Column(
                [
                    name,
                    description,
                    price,
                    stock,
                    prescription,
                    active,
                    error
                ],
                tight=True,
                width=340,
                scroll=ft.ScrollMode.AUTO
            ),
            actions=[
                text_button(
                    "Cancel",
                    lambda e: close_dialog(page, dialog)
                ),
                primary_button(
                    "Save",
                    save
                )
            ]
        )

        open_dialog(page, dialog)

    def render_products():

        term = (
            product_search.value or ""
        ).strip().lower()

        rows = []

        for product in cache["products"]:

            if term and term not in (
                product.get("name") or ""
            ).lower():
                continue

            tags = [
                pill(
                    "Active" if product.get("is_active")
                    else "Inactive",
                    ft.Colors.GREEN_700
                    if product.get("is_active")
                    else ft.Colors.BLUE_GREY_500
                )
            ]

            if product.get("requires_prescription"):
                tags.append(
                    pill(
                        "Prescription",
                        ft.Colors.PURPLE_600
                    )
                )

            if int(product.get("stock_quantity") or 0) <= 5:
                tags.append(
                    pill(
                        "Low stock",
                        ft.Colors.RED_700
                    )
                )

            rows.append(
                card(
                    ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(
                                        product.get("name") or "Product",
                                        weight=ft.FontWeight.BOLD
                                    ),
                                    ft.Text(
                                        f"{safe_money(product.get('price'))}"
                                        f" · Stock {product.get('stock_quantity', 0)}",
                                        size=12,
                                        color=MUTED
                                    ),
                                    ft.Row(
                                        tags,
                                        spacing=6,
                                        wrap=True
                                    )
                                ],
                                expand=True,
                                spacing=3
                            ),

                            ft.IconButton(
                                ft.Icons.EDIT,
                                icon_color=BLUE,
                                on_click=lambda e, p=product:
                                product_dialog(p)
                            )
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER
                    )
                )
            )

        products_col.controls = rows or [
            empty_state(
                ft.Icons.INVENTORY_2,
                "No products found."
            )
        ]

        page.update()

    @guard
    def load_products(e=None):
        cache["products"] = pharmacy.admin_products()
        render_products()

    products_view = tab_view(
        ft.Row(
            [
                product_search,
                primary_button(
                    "Add",
                    lambda e: product_dialog(),
                    icon=ft.Icons.ADD
                )
            ]
        ),
        products_col
    )

    # =====================================================
    # CUSTOMERS
    # =====================================================

    customers_col = ft.Column(spacing=10)

    customer_search = ft.TextField(
        hint_text="Search customers",
        prefix_icon=ft.Icons.SEARCH,
        border_radius=12,
        on_change=lambda e: render_customers()
    )

    customer_cache = {"rows": []}

    def customer_dialog(customer):

        def message_customer(e):
            close_dialog(page, dialog)
            open_thread(
                customer["id"],
                customer.get("full_name") or "Customer"
            )

        def notify_customer(e):
            close_dialog(page, dialog)
            send_notification_dialog(
                customer["id"],
                customer.get("full_name") or "Customer"
            )

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                customer.get("full_name") or "Customer"
            ),
            content=ft.Column(
                [
                    ft.Text(
                        f"Phone: {customer.get('phone') or '-'}"
                    ),
                    ft.Text(
                        f"Address: {customer.get('address') or '-'}"
                    ),
                    ft.Text(
                        f"Orders: {customer.get('orders', 0)}"
                        f" · Paid: {safe_money(customer.get('spent'))}"
                    )
                ],
                tight=True,
                width=320
            ),
            actions=[
                text_button(
                    "Close",
                    lambda e: close_dialog(page, dialog)
                ),
                outline_button(
                    "Notify",
                    notify_customer
                ),
                primary_button(
                    "Message",
                    message_customer
                )
            ]
        )

        open_dialog(page, dialog)

    def render_customers():

        term = (
            customer_search.value or ""
        ).strip().lower()

        rows = []

        for customer in customer_cache["rows"]:

            search_text = (
                f"{customer.get('full_name') or ''} "
                f"{customer.get('phone') or ''}"
            ).lower()

            if term and term not in search_text:
                continue

            initial = (
                customer.get("full_name") or "C"
            )[:1].upper()

            rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Container(
                                content=ft.Text(
                                    initial,
                                    color=WHITE,
                                    weight=ft.FontWeight.BOLD
                                ),
                                bgcolor=BLUE,
                                width=42,
                                height=42,
                                border_radius=21,
                                alignment=ft.Alignment.CENTER
                            ),

                            ft.Column(
                                [
                                    ft.Text(
                                        customer.get("full_name") or "Customer",
                                        weight=ft.FontWeight.BOLD
                                    ),
                                    ft.Text(
                                        f"{customer.get('phone') or 'No phone'}"
                                        f" · {customer.get('orders', 0)} orders"
                                        f" · {safe_money(customer.get('spent'))}",
                                        size=12,
                                        color=MUTED
                                    )
                                ],
                                expand=True,
                                spacing=2
                            ),

                            ft.Icon(
                                ft.Icons.CHEVRON_RIGHT,
                                color=ft.Colors.BLUE_GREY_300
                            )
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12
                    ),
                    padding=12,
                    bgcolor=WHITE,
                    border_radius=14,
                    on_click=lambda e, c=customer:
                    customer_dialog(c)
                )
            )

        customers_col.controls = rows or [
            empty_state(
                ft.Icons.PEOPLE_OUTLINE,
                "No customers found."
            )
        ]

        page.update()

    @guard
    def load_customers(e=None):
        customer_cache["rows"] = pharmacy.customers()
        render_customers()

    customers_view = tab_view(
        customer_search,
        customers_col
    )

    # =====================================================
    # NOTIFICATIONS
    # =====================================================

    def send_notification_dialog(customer_id=None, name=""):

        title = ft.TextField(label="Title")

        body = ft.TextField(
            label="Message",
            multiline=True,
            min_lines=3
        )

        error = ft.Text(
            "",
            color=ft.Colors.RED_700,
            size=12
        )

        def send(e):

            try:
                result = pharmacy.send_notification(
                    title.value or "",
                    body.value or "",
                    customer_id
                )

                close_dialog(page, dialog)

                notify(
                    page,
                    f"Notification request completed. Result: {result}"
                )

            except Exception as ex:
                error.value = str(ex)
                page.update()

        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text(
                f"Notify {name}"
                if customer_id
                else "Notify all customers"
            ),
            content=ft.Column(
                [title, body, error],
                tight=True,
                width=320
            ),
            actions=[
                text_button(
                    "Cancel",
                    lambda e: close_dialog(page, dialog)
                ),
                primary_button(
                    "Send",
                    send
                )
            ]
        )

        open_dialog(page, dialog)

    # =====================================================
    # SUPPORT INBOX
    # =====================================================

    inbox_list = ft.Column(spacing=8)

    @guard
    def load_inbox(e=None):

        rows = []

        for thread in pharmacy.support_threads():

            customer_id = thread.get("customer_id")
            name = thread.get("name") or "Customer"

            rows.append(
                ft.Container(
                    content=ft.Row(
                        [
                            ft.Column(
                                [
                                    ft.Text(
                                        name,
                                        weight=ft.FontWeight.BOLD
                                    ),
                                    ft.Text(
                                        thread.get("last_body") or "",
                                        size=12,
                                        color=MUTED,
                                        max_lines=1,
                                        overflow=ft.TextOverflow.ELLIPSIS
                                    ),
                                    ft.Text(
                                        fmt_dt(thread.get("last_at")),
                                        size=10,
                                        color=MUTED
                                    )
                                ],
                                expand=True,
                                spacing=2
                            ),

                            (
                                pill(
                                    f"{thread.get('unread', 0)} new",
                                    ft.Colors.RED_700
                                )
                                if thread.get("unread", 0)
                                else ft.Container()
                            )
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER
                    ),
                    padding=12,
                    bgcolor=WHITE,
                    border_radius=14,
                    on_click=lambda e, cid=customer_id, n=name:
                    open_thread(cid, n)
                )
            )

        inbox_list.controls = rows or [
            empty_state(
                ft.Icons.SUPPORT_AGENT,
                "No support conversations yet."
            )
        ]

        page.update()
        load_counts()

    inbox_view = tab_view(
        ft.Row(
            [
                ft.Text(
                    "Customer conversations",
                    color=MUTED,
                    expand=True
                ),
                ft.IconButton(
                    ft.Icons.REFRESH,
                    on_click=load_inbox
                )
            ]
        ),
        inbox_list
    )

    # =====================================================
    # SUPPORT CHAT
    # =====================================================

    def open_thread(customer_id, name):

        chat = ft.Column(
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            auto_scroll=True
        )

        message_box = ft.TextField(
            hint_text="Type your reply...",
            expand=True,
            border_radius=20
        )

        def load(e=None):

            try:
                messages = pharmacy.support_messages(
                    customer_id
                )

                chat.controls = [
                    bubble(
                        message.get("body") or "",
                        message.get("sender_role") == "admin",
                        fmt_dt(message.get("created_at"))
                    )
                    for message in messages
                ] or [
                    empty_state(
                        ft.Icons.CHAT_BUBBLE_OUTLINE,
                        "No messages yet."
                    )
                ]

                unread = any(
                    message.get("sender_role") == "customer"
                    and not message.get("is_read")
                    for message in messages
                )

                if unread:
                    pharmacy.mark_thread_read_admin(
                        customer_id
                    )
                    load_counts()

                page.update()

            except Exception as ex:
                notify(page, str(ex), True)

        def send(e=None):

            try:
                text = (
                    message_box.value or ""
                ).strip()

                if not text:
                    return

                # Correct PharmacyService signature:
                # admin_reply(customer_id, body)
                pharmacy.admin_reply(
                    customer_id,
                    text
                )

                message_box.value = ""
                load()

            except Exception as ex:
                notify(page, str(ex), True)

        message_box.on_submit = send

        shell().open_page(
            name,
            ft.Column(
                [
                    ft.Row(
                        [
                            text_button(
                                "← All conversations",
                                lambda e: open_inbox()
                            ),
                            ft.IconButton(
                                ft.Icons.REFRESH,
                                on_click=load
                            )
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN
                    ),

                    chat,

                    ft.Row(
                        [
                            message_box,
                            ft.IconButton(
                                ft.Icons.SEND,
                                icon_color=BLUE,
                                on_click=send
                            )
                        ]
                    )
                ],
                expand=True,
                spacing=6
            ),
            load
        )

    # =====================================================
    # HISTORY
    # =====================================================

    def open_history():

        listing = ft.Column(spacing=10)

        def load(e=None):

            try:
                if history_bar.index == 0:

                    rows = [
                        order_card(order)
                        for order in pharmacy.all_orders(limit=200)
                        if order.get("status") in CLOSED
                    ]

                    empty_message = (
                        "No completed or cancelled orders yet."
                    )

                else:

                    rows = [
                        payment_card(payment, False)
                        for payment in pharmacy.all_payments(limit=200)
                        if payment.get("status") != "pending"
                    ]

                    empty_message = (
                        "No reviewed payments yet."
                    )

                listing.controls = rows or [
                    empty_state(
                        ft.Icons.HISTORY,
                        empty_message
                    )
                ]

                page.update()

            except Exception as ex:
                notify(page, str(ex), True)

        history_bar = ChipBar(
            page,
            ["Closed orders", "Payments"],
            load
        )

        shell().open_page(
            "History",
            ft.Column(
                [
                    history_bar.control,
                    tab_view(listing)
                ],
                expand=True,
                spacing=10
            ),
            load
        )

    # =====================================================
    # ADMIN PROFILE
    # =====================================================

    def open_profile():

        name = ft.TextField(
            label="Full name",
            value=user.get("full_name") or "",
            border_radius=12
        )

        phone = ft.TextField(
            label="Phone",
            value=user.get("phone") or "",
            border_radius=12
        )

        new_password = ft.TextField(
            label="New password (minimum 8 characters)",
            password=True,
            can_reveal_password=True,
            border_radius=12
        )

        def save_profile(e):

            try:
                row = pharmacy.update_profile(
                    uid,
                    name.value or "",
                    phone.value or "",
                    user.get("address") or ""
                )

                if isinstance(row, dict):
                    user.update(row)

                notify(page, "Profile updated.")
                page.update()

            except Exception as ex:
                notify(page, str(ex), True)

        def change_password(e):

            try:
                password = new_password.value or ""

                if len(password) < 8:
                    raise ValueError(
                        "Password must contain at least 8 characters."
                    )

                if not auth:
                    raise ValueError(
                        "Password change is unavailable."
                    )

                auth.update_password(password)

                new_password.value = ""

                notify(page, "Password changed.")
                page.update()

            except Exception as ex:
                notify(page, str(ex), True)

        profile_content = tab_view(
            card(
                ft.Row(
                    [
                        ft.Container(
                            ft.Text(
                                (user.get("full_name") or "A")[:1].upper(),
                                size=26,
                                weight=ft.FontWeight.BOLD,
                                color=WHITE
                            ),
                            bgcolor=NAVY,
                            width=60,
                            height=60,
                            border_radius=30,
                            alignment=ft.Alignment.CENTER
                        ),

                        ft.Column(
                            [
                                ft.Text(
                                    user.get("full_name") or "Admin",
                                    size=18,
                                    weight=ft.FontWeight.BOLD
                                ),
                                ft.Text(
                                    getattr(auth, "email", "") or "",
                                    size=12,
                                    color=MUTED
                                ),
                                pill("Admin", NAVY)
                            ],
                            spacing=3,
                            expand=True
                        )
                    ],
                    spacing=14
                )
            ),

            name,
            phone,

            primary_button(
                "Save changes",
                save_profile
            ),

            heading("Security", 16),

            new_password,

            outline_button(
                "Change password",
                change_password
            ),

            ft.Divider(),

            outline_button(
                "Sign out",
                lambda e: logout(),
                icon=ft.Icons.LOGOUT
            )
        )

        shell().open_page(
            "Admin profile",
            profile_content
        )

    # =====================================================
    # MORE MENU
    # =====================================================

    more_view = tab_view(
        heading("More"),

        menu_tile(
            ft.Icons.SUPPORT_AGENT,
            "Support inbox",
            "Read and reply to customer messages",
            lambda e: open_inbox()
        ),

        menu_tile(
            ft.Icons.CAMPAIGN,
            "Send notification",
            "Broadcast an announcement to all customers",
            lambda e: send_notification_dialog()
        ),

        menu_tile(
            ft.Icons.HISTORY,
            "History",
            "Closed orders and reviewed payments",
            lambda e: open_history()
        ),

        menu_tile(
            ft.Icons.PERSON,
            "My profile",
            "Your account and password",
            lambda e: open_profile()
        ),

        ft.Divider(),

        outline_button(
            "Sign out",
            lambda e: logout(),
            icon=ft.Icons.LOGOUT
        )
    )

    # =====================================================
    # MAIN NAVIGATION
    # =====================================================

    tabs = [
        {
            "label": "Dashboard",
            "icon": ft.Icons.DASHBOARD,
            "view": dash,
            "load": load_dashboard
        },
        {
            "label": "Orders",
            "icon": ft.Icons.RECEIPT_LONG,
            "view": orders_view,
            "load": load_orders_tab
        },
        {
            "label": "Products",
            "icon": ft.Icons.INVENTORY_2,
            "view": products_view,
            "load": load_products
        },
        {
            "label": "Customers",
            "icon": ft.Icons.PEOPLE,
            "view": customers_view,
            "load": load_customers
        },
        {
            "label": "More",
            "icon": ft.Icons.MENU,
            "view": more_view
        }
    ]

    actions = [
        {
            "key": "support",
            "icon": ft.Icons.SUPPORT_AGENT,
            "tooltip": "Support inbox",
            "on_click": lambda e: open_inbox()
        },
        {
            "key": "send",
            "icon": ft.Icons.CAMPAIGN,
            "tooltip": "Send notification",
            "on_click": lambda e: send_notification_dialog()
        }
    ]

    S["shell"] = build_shell(
        page,
        "Pharmacy admin",
        tabs,
        logout,
        actions=actions,
        after_nav=load_counts
    )

    S["shell"].select(0)
