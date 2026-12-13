
from datetime import date

import flet as ft

from config import settings
from ui import (
    BLUE, MUTED, NAVY, WHITE, ChipBar, bubble, build_shell, card,
    close_dialog, confirm_dialog, empty_state, fmt_dt, fmt_time,
    heading, menu_tile, money, notify, open_dialog, order_card,
    outline_button, pill, primary_button, short_id, stat_card,
    tab_view, text_button, STATUS_COLORS
)


ACTIVE = ('pending', 'confirmed', 'dispatched')
CLOSED = ('delivered', 'cancelled')

TIPS = [
    'Drink water regularly, especially in hot weather.',
    'Finish prescribed antibiotics even if you feel better.',
    'Store medicines in a cool, dry place away from children.',
    'Check expiry dates before taking any medicine.',
    'Ask a pharmacist before combining medicines or supplements.',
    'Wash your hands for at least 20 seconds.',
    'Regular blood pressure checks help catch problems early.',
]


def customer_home(page, user, pharmacy, ai, logout, auth=None):

    uid = user['id']
    cart = {}
    S = {}

    # ============================================================
    # SHELL AND ERROR HANDLING
    # ============================================================

    def shell():
        return S['shell']

    def guard(fn):
        def run(e=None):
            try:
                fn()
            except Exception as ex:
                notify(page, ex, True)
        return run

    def load_counts():
        try:
            shell().set_badge(
                'notif',
                pharmacy.unread_notifications(uid)
            )

            shell().set_badge(
                'support',
                pharmacy.unread_support_customer(uid)
            )

            page.update()

        except Exception:
            pass

    # ============================================================
    # DASHBOARD
    # ============================================================

    dash = ft.Column(
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )

    def go_shop(sub):
        shell().select(1)
        shop_bar.pick(sub)

    @guard
    def load_dashboard():

        orders = pharmacy.customer_orders(uid)

        active = [
            o for o in orders
            if o.get('status') in ACTIVE
        ]

        unread = pharmacy.unread_notifications(uid)

        rems = [
            r for r in pharmacy.reminders(uid)
            if r.get('is_active')
        ]

        first = (
            user.get('full_name') or 'there'
        ).split(' ')[0]

        rows = [
            ft.Text(
                f'• {fmt_time(r["remind_time"])}  {r["title"]}'
            )
            for r in rems[:4]
        ] or [
            ft.Text('No reminders set.', color=MUTED)
        ]

        recent = [
            order_card(o)
            for o in orders[:2]
        ]

        dash.controls = [

            ft.Container(
                content=ft.Column([
                    ft.Text(
                        f'Hello, {first} 👋',
                        size=22,
                        weight=ft.FontWeight.BOLD,
                        color=WHITE
                    ),
                    ft.Text(
                        'How can we help you today?',
                        color=ft.Colors.WHITE70
                    ),
                ], spacing=4),
                bgcolor=NAVY,
                padding=20,
                border_radius=18
            ),

            ft.Row([
                stat_card(
                    'Active orders',
                    len(active),
                    ft.Icons.LOCAL_SHIPPING,
                    BLUE,
                    155
                ),

                stat_card(
                    'Unread alerts',
                    unread,
                    ft.Icons.NOTIFICATIONS,
                    ft.Colors.ORANGE_700,
                    155
                ),
            ], wrap=True, spacing=12, run_spacing=12),

            heading('Quick actions', 16),

            ft.Row([
                outline_button(
                    'Shop',
                    lambda e: go_shop(0),
                    icon=ft.Icons.STOREFRONT
                ),

                outline_button(
                    'My cart',
                    lambda e: go_shop(1),
                    icon=ft.Icons.SHOPPING_CART
                ),

                outline_button(
                    'Care',
                    lambda e: shell().select(2),
                    icon=ft.Icons.MEDICAL_SERVICES
                ),
            ], wrap=True, spacing=8, run_spacing=8),

            ft.Row([
                heading('Today’s reminders', 16),
                text_button(
                    'Manage',
                    lambda e: open_reminders()
                ),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),

            card(ft.Column(rows, spacing=4)),

            heading('Recent orders', 16),

            *(
                recent or [
                    empty_state(
                        ft.Icons.RECEIPT_LONG,
                        'No orders yet. Visit the shop to get started.'
                    )
                ]
            ),

            card(ft.Column([
                ft.Row([
                    ft.Icon(
                        ft.Icons.LIGHTBULB,
                        color=ft.Colors.AMBER_700
                    ),
                    ft.Text(
                        'Health tip',
                        weight=ft.FontWeight.BOLD
                    ),
                ]),

                ft.Text(
                    TIPS[date.today().weekday() % len(TIPS)],
                    color=MUTED
                ),
            ], spacing=6)),
        ]

        page.update()
        load_counts()

    # ============================================================
    # SHOP - PRODUCT BROWSING
    # ============================================================

    search = ft.TextField(
        hint_text='Search medicines & health products',
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        border_radius=12,
        on_submit=lambda e: load_products()
    )

    products_view = ft.Column(spacing=10)

    def add_product(p):

        stock = int(p.get('stock_quantity') or 0)

        if stock < 1:
            notify(page, 'This product is out of stock.', True)
            return

        item = cart.setdefault(
            p['id'],
            {
                'name': p['name'],
                'price': float(p['price']),
                'qty': 0,
                'stock': stock
            }
        )

        item['stock'] = stock

        if item['qty'] >= stock:
            notify(
                page,
                f"Only {stock} of {p['name']} available.",
                True
            )
            return

        item['qty'] += 1

        refresh_cart()

        notify(page, f"Added {p['name']} to cart.")

    @guard
    def load_products():

        cards = []

        for p in pharmacy.products(search.value or ''):

            stock = int(p.get('stock_quantity') or 0)
            rx = bool(p.get('requires_prescription'))

            tags = [
                pill(
                    f'{stock} in stock' if stock else 'Out of stock',
                    ft.Colors.GREEN_700 if stock > 5
                    else (
                        ft.Colors.ORANGE_700
                        if stock
                        else ft.Colors.RED_700
                    )
                )
            ]

            if rx:
                tags.append(
                    pill('Prescription', ft.Colors.PURPLE_600)
                )

            cards.append(
                card(
                    ft.Row([
                        ft.Container(
                            ft.Icon(
                                ft.Icons.MEDICATION,
                                color=BLUE,
                                size=28
                            ),
                            bgcolor='#E3F0FA',
                            border_radius=12,
                            padding=12
                        ),

                        ft.Column([
                            ft.Text(
                                p['name'],
                                weight=ft.FontWeight.BOLD
                            ),

                            ft.Text(
                                p.get('description') or '',
                                size=12,
                                color=MUTED,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS
                            ),

                            ft.Text(
                                money(p['price']),
                                weight=ft.FontWeight.BOLD,
                                color=BLUE
                            ),

                            ft.Row(
                                tags,
                                spacing=6,
                                wrap=True
                            ),

                            ft.Text(
                                'Prescription items are not available for online checkout yet.',
                                size=11,
                                color=MUTED,
                                visible=rx
                            ),
                        ], expand=True, spacing=3),

                        ft.IconButton(
                            ft.Icons.ADD_SHOPPING_CART,
                            icon_color=BLUE,
                            disabled=stock < 1 or rx,
                            on_click=lambda e, item=p: add_product(item)
                        ),

                    ], vertical_alignment=ft.CrossAxisAlignment.START, spacing=10)
                )
            )

        products_view.controls = cards or [
            empty_state(
                ft.Icons.SEARCH_OFF,
                'No products found.'
            )
        ]

        page.update()

    browse_col = tab_view(
        ft.Row([
            search,
            ft.IconButton(
                ft.Icons.SEARCH,
                icon_color=BLUE,
                on_click=lambda e: load_products()
            )
        ]),
        products_view
    )

    # ============================================================
    # SHOP - CART
    # ============================================================

    cart_list = ft.Column(spacing=8)

    total_text = ft.Text(
        '',
        size=18,
        weight=ft.FontWeight.BOLD,
        color=NAVY
    )

    checkout_btn = primary_button(
        'Checkout',
        lambda e: open_checkout(),
        disabled=True
    )

    cart_col = tab_view(
        cart_list,
        total_text,
        checkout_btn
    )

    def cart_total():
        return sum(
            i['price'] * i['qty']
            for i in cart.values()
        )

    def cart_count():
        return sum(
            i['qty']
            for i in cart.values()
        )

    def change_qty(pid, delta):

        item = cart.get(pid)

        if not item:
            return

        item['qty'] = min(
            item['qty'] + delta,
            item['stock'],
            100
        )

        if item['qty'] < 1:
            del cart[pid]

        refresh_cart()

    def refresh_cart():

        rows = []

        for pid, i in cart.items():

            rows.append(
                card(
                    ft.Row([
                        ft.Column([
                            ft.Text(
                                i['name'],
                                weight=ft.FontWeight.BOLD
                            ),

                            ft.Text(
                                f"{money(i['price'])} each · "
                                f"{money(i['price'] * i['qty'])}",
                                size=12,
                                color=MUTED
                            ),
                        ], expand=True, spacing=2),

                        ft.IconButton(
                            ft.Icons.REMOVE_CIRCLE_OUTLINE,
                            on_click=lambda e, p=pid: change_qty(p, -1)
                        ),

                        ft.Text(
                            str(i['qty']),
                            weight=ft.FontWeight.BOLD
                        ),

                        ft.IconButton(
                            ft.Icons.ADD_CIRCLE_OUTLINE,
                            on_click=lambda e, p=pid: change_qty(p, 1)
                        ),

                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
                )
            )

        cart_list.controls = rows or [
            empty_state(
                ft.Icons.SHOPPING_CART_OUTLINED,
                'Your cart is empty.\nAdd items from Browse.'
            )
        ]

        total_text.value = (
            f'Total: {money(cart_total())}'
            if cart else ''
        )

        checkout_btn.disabled = not cart

        n = cart_count()

        shop_bar.set_labels([
            'Browse',
            f'Cart ({n})' if n else 'Cart',
            'Orders'
        ])

        if 'shell' in S:
            shell().refresh_bar()
        else:
            page.update()

    # ============================================================
    # CHECKOUT
    # ============================================================

    def open_checkout():

        if not cart:
            notify(page, 'Your cart is empty.', True)
            return

        address = ft.TextField(
            label='Delivery address',
            value=user.get('address') or '',
            multiline=True,
            min_lines=2,
            border_radius=12
        )

        notes = ft.TextField(
            label='Order notes (optional)',
            multiline=True,
            border_radius=12
        )

        lines = [
            ft.Row([
                ft.Text(
                    f"{i['qty']} × {i['name']}",
                    expand=True
                ),
                ft.Text(
                    money(i['price'] * i['qty'])
                ),
            ])
            for i in cart.values()
        ]

        def place(e):

            try:

                items = [
                    {
                        'product_id': k,
                        'quantity': v['qty']
                    }
                    for k, v in cart.items()
                ]

                order = pharmacy.create_order(
                    items,
                    address.value or '',
                    notes.value or ''
                )

                cart.clear()

                refresh_cart()
                load_products()

                shell().close_page()

                open_payment(order)

            except Exception as ex:
                notify(page, ex, True)

        shell().open_page(
            'Checkout',
            tab_view(
                card(
                    ft.Column([
                        ft.Text(
                            'Order summary',
                            weight=ft.FontWeight.BOLD
                        ),

                        *lines,

                        ft.Divider(),

                        ft.Row([
                            ft.Text(
                                'Total',
                                weight=ft.FontWeight.BOLD,
                                expand=True
                            ),

                            ft.Text(
                                money(cart_total()),
                                weight=ft.FontWeight.BOLD,
                                color=BLUE
                            ),
                        ]),
                    ], spacing=6)
                ),

                address,
                notes,

                card(
                    ft.Column([
                        ft.Row([
                            ft.Icon(
                                ft.Icons.ACCOUNT_BALANCE,
                                color=BLUE
                            ),
                            ft.Text(
                                'Pay by bank transfer',
                                weight=ft.FontWeight.BOLD
                            ),
                        ]),

                        ft.Text(
                            'After placing the order you will see the account details to transfer to. '
                            'Your order is confirmed once the pharmacy verifies your transfer.',
                            size=12,
                            color=MUTED
                        ),
                    ], spacing=6)
                ),

                primary_button('Place order', place)
            )
        )

    # ============================================================
    # PAYMENT DETAILS
    # ============================================================

    def detail_row(label, value):

        return ft.Row([
            ft.Text(
                label,
                color=MUTED,
                size=12,
                width=110
            ),

            ft.Text(
                str(value or ''),
                weight=ft.FontWeight.BOLD,
                selectable=True,
                expand=True
            ),
        ])

    def open_payment(order):

        order_id = order['id']

        ref = 'RJ-' + short_id(order_id).upper()

        payer = ft.TextField(
            label='Name on the account you paid from',
            border_radius=12
        )

        txn = ft.TextField(
            label='Transfer reference / teller no. (optional)',
            border_radius=12
        )

        def paid(e):

            try:

                if not (payer.value or '').strip():
                    notify(
                        page,
                        'Enter the name on the paying account.',
                        True
                    )
                    return

                pharmacy.submit_payment(
                    order_id,
                    payer.value or '',
                    txn.value or ''
                )

                notify(
                    page,
                    'Payment submitted. We will confirm it shortly.'
                )

                shell().close_page()
                shop_bar.pick(2)

            except Exception as ex:
                notify(page, ex, True)

        shell().open_page(
            'Pay by transfer',
            tab_view(
                card(
                    ft.Column([
                        ft.Text(
                            'Order placed ✅',
                            weight=ft.FontWeight.BOLD,
                            size=16
                        ),

                        ft.Text(
                            f'Order #{short_id(order_id)}',
                            color=MUTED
                        ),

                        ft.Text(
                            money(order.get('total_amount')),
                            size=26,
                            weight=ft.FontWeight.BOLD,
                            color=BLUE
                        ),

                        ft.Text(
                            'Transfer exactly this amount to:',
                            color=MUTED,
                            size=12
                        ),

                        detail_row('Bank', settings.bank_name),
                        detail_row('Account name', settings.bank_account_name),
                        detail_row('Account number', settings.bank_account_number),
                        detail_row('Narration', ref),

                    ], spacing=6)
                ),

                ft.Text(
                    'Use the narration above so we can match your payment. '
                    'Then tell us who paid:',
                    size=12,
                    color=MUTED
                ),

                payer,
                txn,

                primary_button(
                    'I have made the transfer',
                    paid
                ),

                text_button(
                    'Pay later (find it under Shop → Orders)',
                    lambda e: (
                        shell().close_page(),
                        shop_bar.pick(2)
                    )
                ),
            )
        )

    # ============================================================
    # ACTIVE ORDERS
    # ============================================================

    orders_list = ft.Column(spacing=10)

    orders_col = tab_view(
        ft.Row([
            ft.Text(
                'Active orders',
                weight=ft.FontWeight.BOLD,
                expand=True
            ),

            ft.IconButton(
                ft.Icons.REFRESH,
                on_click=lambda e: load_orders()
            ),
        ]),

        orders_list
    )

    def cancel(order_id):

        try:

            pharmacy.cancel_order(order_id)

            notify(page, 'Order cancelled.')

            load_orders()

        except Exception as ex:
            notify(page, ex, True)

    @guard
    def load_orders():

        pays = {}

        for p in pharmacy.my_payments(uid):
            pays.setdefault(p['order_id'], p)

        cards = []

        for o in pharmacy.customer_orders(uid):

            if o.get('status') not in ACTIVE:
                continue

            pay = pays.get(o['id'])

            paid = o.get('payment_status') == 'paid'

            verifying = bool(
                pay and pay.get('status') == 'pending'
            )

            label = (
                'paid' if paid
                else ('verifying' if verifying else 'unpaid')
            )

            actions = []

            if not paid and not verifying:

                actions.append(
                    primary_button(
                        'Pay now',
                        lambda e, x=o: open_payment(x)
                    )
                )

                if o.get('status') == 'pending':

                    actions.append(
                        outline_button(
                            'Cancel',
                            lambda e, x=o: confirm_dialog(
                                page,
                                'Cancel order',
                                f"Cancel order #{short_id(x['id'])}?",
                                lambda: cancel(x['id'])
                            )
                        )
                    )

            cards.append(
                order_card(o, actions, label)
            )

        orders_list.controls = cards or [
            empty_state(
                ft.Icons.RECEIPT_LONG,
                'No active orders.'
            )
        ]

        page.update()

    shop_views = [
        browse_col,
        cart_col,
        orders_col
    ]

    shop_body = ft.Container(
        content=browse_col,
        expand=True
    )

    def show_shop(i):

        shop_body.content = shop_views[i]

        page.update()

        if i == 0:
            load_products()

        elif i == 1:
            refresh_cart()

        else:
            load_orders()

    shop_bar = ChipBar(
        page,
        ['Browse', 'Cart', 'Orders'],
        show_shop
    )

    shop_view = ft.Column(
        [shop_bar.control, shop_body],
        expand=True,
        spacing=10
    )

    def load_shop():
        show_shop(shop_bar.index)

    # ============================================================
    # CARE AND DIAGNOSTIC SERVICES
    # ============================================================

    services_list = ft.Column(spacing=10)

    def book_dialog(service):

        when = ft.TextField(
            label='Preferred date (YYYY-MM-DD)',
            value=date.today().isoformat()
        )

        where = ft.TextField(
            label='Location / address',
            value=user.get('address') or ''
        )

        note = ft.TextField(
            label='Notes (optional)',
            multiline=True
        )

        err = ft.Text(
            '',
            color=ft.Colors.RED_700,
            size=12
        )

        def submit(e):

            try:

                pharmacy.book_diagnostic(
                    uid,
                    service['id'],
                    when.value or '',
                    where.value or '',
                    note.value or ''
                )

            except Exception as ex:

                err.value = str(ex)
                page.update()
                return

            close_dialog(page, dlg)

            notify(
                page,
                'Booking request sent. The pharmacy will contact you.'
            )

        dlg = ft.AlertDialog(
            modal=True,

            title=ft.Text(
                f"Book: {service['name']}"
            ),

            content=ft.Column(
                [when, where, note, err],
                tight=True,
                width=320
            ),

            actions=[
                text_button(
                    'Cancel',
                    lambda e: close_dialog(page, dlg)
                ),

                primary_button(
                    'Request booking',
                    submit
                )
            ]
        )

        open_dialog(page, dlg)

    @guard
    def load_services():

        rows = []

        for s in pharmacy.diagnostic_services():

            rows.append(
                card(
                    ft.Row([
                        ft.Column([
                            ft.Text(
                                s['name'],
                                weight=ft.FontWeight.BOLD
                            ),

                            ft.Text(
                                s.get('description') or '',
                                size=12,
                                color=MUTED
                            ),

                            ft.Text(
                                money(s.get('price')),
                                weight=ft.FontWeight.BOLD,
                                color=BLUE
                            ),
                        ], expand=True, spacing=3),

                        outline_button(
                            'Book',
                            lambda e, x=s: book_dialog(x)
                        ),
                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
                )
            )

        services_list.controls = rows or [
            empty_state(
                ft.Icons.BIOTECH,
                'No diagnostic services listed yet.'
            )
        ]

        page.update()

    services_col = tab_view(
        card(
            ft.Column([
                ft.Row([
                    ft.Icon(
                        ft.Icons.UPLOAD_FILE,
                        color=BLUE
                    ),

                    ft.Text(
                        'Prescriptions',
                        weight=ft.FontWeight.BOLD
                    ),
                ]),

                ft.Text(
                    'Secure prescription upload from your phone is coming soon. '
                    'Until then, contact the pharmacy through Support to submit one.',
                    size=13,
                    color=MUTED
                ),

                outline_button(
                    'Message support',
                    lambda e: open_support(),
                    icon=ft.Icons.SUPPORT_AGENT
                ),
            ], spacing=6)
        ),

        heading('Diagnostic services', 16),

        services_list
    )

    # ============================================================
    # AI HEALTH ASSISTANT
    # ============================================================

    chat_col = ft.Column(
        spacing=8,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        auto_scroll=True
    )

    question = ft.TextField(
        hint_text='Ask a general health question',
        expand=True,
        border_radius=20,
        on_submit=lambda e: ask()
    )

    chat_col.controls = [
        bubble(
            'Hi! I can share general health information. '
            'I cannot diagnose or prescribe. '
            'For urgent symptoms, seek care from a licensed professional.',
            False
        )
    ]

    def ask():

        q = (question.value or '').strip()

        if not q:
            return

        question.value = ''

        chat_col.controls.append(
            bubble(q, True)
        )

        waiting = bubble(
            'Thinking…',
            False
        )

        chat_col.controls.append(waiting)

        page.update()

        try:
            answer = ai.ask(q)

        except Exception as ex:
            answer = f'Sorry, I could not answer that ({ex}).'

        chat_col.controls[
            chat_col.controls.index(waiting)
        ] = bubble(answer, False)

        page.update()

    ai_col = ft.Column(
        [
            chat_col,

            ft.Row([
                question,

                ft.IconButton(
                    ft.Icons.SEND,
                    icon_color=BLUE,
                    on_click=lambda e: ask()
                )
            ]),

            ft.Text(
                'General information only. Consult a pharmacist or clinician.',
                size=10,
                color=MUTED
            )
        ],
        expand=True,
        spacing=6
    )

    care_body = ft.Container(
        content=services_col,
        expand=True
    )

    def show_care(i):

        care_body.content = (
            services_col if i == 0 else ai_col
        )

        page.update()

        if i == 0:
            load_services()

    care_bar = ChipBar(
        page,
        ['Services', 'AI Assistant'],
        show_care
    )

    care_view = ft.Column(
        [care_bar.control, care_body],
        expand=True,
        spacing=10
    )

    def load_care():
        show_care(care_bar.index)

    # ============================================================
    # HISTORY
    # ============================================================

    history_list = ft.Column(spacing=10)

    @guard
    def load_history():

        i = history_bar.index

        if i == 0:

            rows = [
                order_card(o)
                for o in pharmacy.customer_orders(uid)
                if o.get('status') in CLOSED
            ]

            empty = 'No completed or cancelled orders yet.'

        elif i == 1:

            rows = []

            for p in pharmacy.my_payments(uid):

                status = (
                    'verifying'
                    if p.get('status') == 'pending'
                    else p.get('status', 'unknown')
                )

                rows.append(
                    card(
                        ft.Row([
                            ft.Column([
                                ft.Text(
                                    money(p['amount']),
                                    weight=ft.FontWeight.BOLD
                                ),

                                ft.Text(
                                    f"Order #{short_id(p['order_id'])} · "
                                    f"{fmt_dt(p['created_at'])}",
                                    size=12,
                                    color=MUTED
                                ),

                                ft.Text(
                                    p.get('admin_note') or '',
                                    size=12,
                                    color=MUTED,
                                    visible=bool(p.get('admin_note'))
                                ),
                            ], expand=True, spacing=2),

                            pill(
                                status,
                                STATUS_COLORS.get(status, BLUE)
                            ),
                        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
                    )
                )

            empty = 'No payments yet.'

        else:

            rows = []

            for b in pharmacy.my_bookings(uid):

                name = (
                    b.get('pharmacy_diagnostic_services') or {}
                ).get('name') or 'Diagnostic booking'

                status = b.get('status') or 'requested'

                rows.append(
                    card(
                        ft.Row([
                            ft.Column([
                                ft.Text(
                                    name,
                                    weight=ft.FontWeight.BOLD
                                ),

                                ft.Text(
                                    f"{b.get('preferred_date')} · "
                                    f"{b.get('location') or ''}",
                                    size=12,
                                    color=MUTED
                                ),
                            ], expand=True, spacing=2),

                            pill(
                                status,
                                STATUS_COLORS.get(status, BLUE)
                            ),
                        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
                    )
                )

            empty = 'No bookings yet.'

        history_list.controls = rows or [
            empty_state(
                ft.Icons.HISTORY,
                empty
            )
        ]

        page.update()

    history_bar = ChipBar(
        page,
        ['Orders', 'Payments', 'Bookings'],
        lambda i: load_history()
    )

    history_view = ft.Column(
        [
            history_bar.control,
            tab_view(history_list)
        ],
        expand=True,
        spacing=10
    )

    # ============================================================
    # NOTIFICATIONS
    # ============================================================

    def open_notifications():

        listing = ft.Column(spacing=8)

        @guard
        def load():

            rows = pharmacy.notifications(uid)

            listing.controls = [
                card(
                    ft.Column([
                        ft.Row([
                            ft.Text(
                                n['title'],
                                weight=ft.FontWeight.BOLD,
                                expand=True
                            ),

                            ft.Container(
                                width=8,
                                height=8,
                                bgcolor=ft.Colors.ORANGE_700,
                                border_radius=4,
                                visible=not n.get('is_read')
                            ),
                        ]),

                        ft.Text(
                            n.get('body') or '',
                            size=13
                        ),

                        ft.Text(
                            fmt_dt(n['created_at']),
                            size=11,
                            color=MUTED
                        ),
                    ], spacing=3)
                )
                for n in rows
            ] or [
                empty_state(
                    ft.Icons.NOTIFICATIONS_NONE,
                    'No notifications yet.'
                )
            ]

            page.update()

            if any(not n.get('is_read') for n in rows):

                pharmacy.mark_notifications_read(uid)

                shell().set_badge('notif', 0)

                page.update()

        shell().open_page(
            'Notifications',
            tab_view(listing),
            load
        )

    # ============================================================
    # CUSTOMER SUPPORT
    # ============================================================

    def open_support():

        chat = ft.Column(
            spacing=8,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
            auto_scroll=True
        )

        box = ft.TextField(
            hint_text='Type your message…',
            expand=True,
            border_radius=20,
            on_submit=lambda e: send()
        )

        @guard
        def load():

            msgs = pharmacy.support_messages(uid)

            chat.controls = [
                bubble(
                    m['body'],
                    m['sender_role'] == 'customer',
                    fmt_dt(m['created_at'])
                )
                for m in msgs
            ] or [
                empty_state(
                    ft.Icons.SUPPORT_AGENT,
                    'Send us a message and our team will reply here.'
                )
            ]

            page.update()

            if any(
                m['sender_role'] == 'admin' and not m.get('is_read')
                for m in msgs
            ):

                pharmacy.mark_support_read_customer(uid)

                shell().set_badge('support', 0)

                page.update()

        def send():

            message = (box.value or '').strip()

            if not message:
                return

            try:

                pharmacy.send_support_message(
                    uid,
                    message
                )

                box.value = ''

                load()

            except Exception as ex:
                notify(page, ex, True)

        shell().open_page(
            'Support',

            ft.Column([
                ft.Row([
                    ft.Text(
                        'Chat with the pharmacy team',
                        size=12,
                        color=MUTED,
                        expand=True
                    ),

                    ft.IconButton(
                        ft.Icons.REFRESH,
                        on_click=lambda e: load()
                    )
                ]),

                chat,

                ft.Row([
                    box,

                    ft.IconButton(
                        ft.Icons.SEND,
                        icon_color=BLUE,
                        on_click=lambda e: send()
                    )
                ]),
            ], expand=True, spacing=6),

            load
        )

    # ============================================================
    # MEDICATION REMINDERS
    # ============================================================

    def open_reminders():

        listing = ft.Column(spacing=8)

        @guard
        def load():

            rows = pharmacy.reminders(uid)

            cards = []

            for r in rows:

                sw = ft.Switch(
                    value=bool(r.get('is_active')),
                    on_change=lambda e, rid=r['id']: toggle(
                        rid,
                        e.control.value
                    )
                )

                cards.append(
                    card(
                        ft.Row([
                            ft.Column([
                                ft.Text(
                                    f"{fmt_time(r['remind_time'])} · {r['title']}",
                                    weight=ft.FontWeight.BOLD
                                ),

                                ft.Text(
                                    r.get('note') or '',
                                    size=12,
                                    color=MUTED,
                                    visible=bool(r.get('note'))
                                ),
                            ], expand=True, spacing=2),

                            sw,

                            ft.IconButton(
                                ft.Icons.DELETE_OUTLINE,
                                icon_color=ft.Colors.RED_700,
                                on_click=lambda e, rid=r['id']: remove(rid)
                            ),
                        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
                    )
                )

            listing.controls = cards or [
                empty_state(
                    ft.Icons.ALARM,
                    'No reminders yet. Tap “Add reminder”.'
                )
            ]

            page.update()

        def toggle(rid, value):

            try:

                pharmacy.set_reminder_active(
                    rid,
                    value
                )

            except Exception as ex:
                notify(page, ex, True)

        def remove(rid):

            try:

                pharmacy.delete_reminder(rid)

                load()

            except Exception as ex:
                notify(page, ex, True)

        def add_dialog(e=None):

            title = ft.TextField(
                label='Reminder (e.g. Take Vitamin C)'
            )

            at = ft.TextField(
                label='Time (HH:MM, 24-hour)',
                value='08:00'
            )

            note = ft.TextField(
                label='Note (optional)'
            )

            err = ft.Text(
                '',
                color=ft.Colors.RED_700,
                size=12
            )

            def save(ev):

                try:

                    pharmacy.add_reminder(
                        uid,
                        title.value or '',
                        at.value or '',
                        note.value or ''
                    )

                except Exception as ex:

                    err.value = str(ex)
                    page.update()
                    return

                close_dialog(page, dlg)

                load()

            dlg = ft.AlertDialog(
                modal=True,

                title=ft.Text('Add reminder'),

                content=ft.Column(
                    [title, at, note, err],
                    tight=True,
                    width=320
                ),

                actions=[
                    text_button(
                        'Cancel',
                        lambda ev: close_dialog(page, dlg)
                    ),

                    primary_button(
                        'Save',
                        save
                    )
                ]
            )

            open_dialog(page, dlg)

        shell().open_page(
            'Reminders',

            tab_view(
                primary_button(
                    'Add reminder',
                    add_dialog,
                    icon=ft.Icons.ADD
                ),

                ft.Text(
                    'Reminders show on your dashboard. Keep the app open '
                    'or check it at these times.',
                    size=12,
                    color=MUTED
                ),

                listing
            ),

            load
        )

    # ============================================================
    # CUSTOMER PROFILE
    # ============================================================

    profile_col = ft.Column(
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH
    )

    def load_profile():

        name = ft.TextField(
            label='Full name',
            value=user.get('full_name') or '',
            border_radius=12
        )

        phone = ft.TextField(
            label='Phone',
            value=user.get('phone') or '',
            border_radius=12
        )

        address = ft.TextField(
            label='Default delivery address',
            value=user.get('address') or '',
            multiline=True,
            min_lines=2,
            border_radius=12
        )

        new_pw = ft.TextField(
            label='New password (min 8 characters)',
            password=True,
            can_reveal_password=True,
            border_radius=12
        )

        def save(e):

            try:

                row = pharmacy.update_profile(
                    uid,
                    name.value or '',
                    phone.value or '',
                    address.value or ''
                )

                user.update(row)

                notify(page, 'Profile updated.')

                load_profile()

            except Exception as ex:
                notify(page, ex, True)

        def change_pw(e):

            try:

                if not auth:
                    raise ValueError(
                        'Password change is unavailable.'
                    )

                if len(new_pw.value or '') < 8:
                    raise ValueError(
                        'Password must contain at least 8 characters.'
                    )

                auth.update_password(
                    new_pw.value or ''
                )

                new_pw.value = ''

                notify(page, 'Password changed.')

                page.update()

            except Exception as ex:
                notify(page, ex, True)

        initial = (
            user.get('full_name') or 'C'
        )[:1].upper()

        profile_col.controls = [

            card(
                ft.Row([
                    ft.Container(
                        ft.Text(
                            initial,
                            size=26,
                            weight=ft.FontWeight.BOLD,
                            color=WHITE
                        ),
                        bgcolor=BLUE,
                        width=60,
                        height=60,
                        border_radius=30,
                        alignment=ft.Alignment.CENTER
                    ),

                    ft.Column([
                        ft.Text(
                            user.get('full_name') or 'Customer',
                            size=18,
                            weight=ft.FontWeight.BOLD
                        ),

                        ft.Text(
                            getattr(auth, 'email', '') or '',
                            size=12,
                            color=MUTED
                        ),

                        pill('Customer', BLUE),

                    ], spacing=3, expand=True),

                ], spacing=14)
            ),

            menu_tile(
                ft.Icons.ALARM,
                'Reminders',
                'Medication and appointment reminders',
                lambda e: open_reminders()
            ),

            menu_tile(
                ft.Icons.NOTIFICATIONS,
                'Notifications',
                'Updates from the pharmacy',
                lambda e: open_notifications()
            ),

            menu_tile(
                ft.Icons.SUPPORT_AGENT,
                'Support chat',
                'Message the pharmacy team',
                lambda e: open_support()
            ),

            heading('Account details', 16),

            name,
            phone,
            address,

            primary_button(
                'Save changes',
                save
            ),

            heading('Security', 16),

            new_pw,

            outline_button(
                'Change password',
                change_pw
            ),

            ft.Divider(),

            outline_button(
                'Sign out',
                lambda e: logout(),
                icon=ft.Icons.LOGOUT
            ),

            ft.Text(
                'Your account is separate from RescueJah Savings.',
                size=11,
                color=MUTED
            ),
        ]

        page.update()

    # ============================================================
    # MAIN NAVIGATION
    # ============================================================

    tabs = [

        {
            'label': 'Home',
            'icon': ft.Icons.DASHBOARD,
            'view': dash,
            'load': load_dashboard
        },

        {
            'label': 'Shop',
            'icon': ft.Icons.STOREFRONT,
            'view': shop_view,
            'load': load_shop,
            'badge': cart_count
        },

        {
            'label': 'Care',
            'icon': ft.Icons.MEDICAL_SERVICES,
            'view': care_view,
            'load': load_care
        },

        {
            'label': 'History',
            'icon': ft.Icons.HISTORY,
            'view': history_view,
            'load': load_history
        },

        {
            'label': 'Profile',
            'icon': ft.Icons.PERSON,
            'view': profile_col,
            'load': load_profile
        },
    ]

    actions = [

        {
            'key': 'reminders',
            'icon': ft.Icons.ALARM,
            'tooltip': 'Reminders',
            'on_click': lambda e: open_reminders()
        },

        {
            'key': 'support',
            'icon': ft.Icons.SUPPORT_AGENT,
            'tooltip': 'Support',
            'on_click': lambda e: open_support()
        },

        {
            'key': 'notif',
            'icon': ft.Icons.NOTIFICATIONS,
            'tooltip': 'Notifications',
            'on_click': lambda e: open_notifications()
        },
    ]

    S['shell'] = build_shell(
        page,
        'RescueJah Pharmacy',
        tabs,
        logout,
        actions=actions,
        after_nav=load_counts
    )

    refresh_cart()

    S['shell'].select(0)
