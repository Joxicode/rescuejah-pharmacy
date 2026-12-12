from datetime import date

import flet as ft

NAVY = '#102A43'
BLUE = '#1769AA'
BG = '#F3F6FA'
MUTED = ft.Colors.BLUE_GREY_600
WHITE = ft.Colors.WHITE

STATUS_COLORS = {
    'pending': ft.Colors.ORANGE_700, 'confirmed': ft.Colors.BLUE_700,
    'dispatched': ft.Colors.INDIGO_600, 'delivered': ft.Colors.GREEN_700,
    'cancelled': ft.Colors.RED_700, 'paid': ft.Colors.GREEN_700, 'unpaid': ft.Colors.BLUE_GREY_500,
}
# (button label, next status) per current status
NEXT_STATUS = {
    'pending': [('Confirm', 'confirmed'), ('Cancel', 'cancelled')],
    'confirmed': [('Dispatch', 'dispatched'), ('Cancel', 'cancelled')],
    'dispatched': [('Mark delivered', 'delivered')],
}


# ---------------------------------------------------------------- helpers
def notify(page, message, error=False):
    bar = ft.SnackBar(content=ft.Text(str(message)), bgcolor=ft.Colors.RED_700 if error else ft.Colors.GREEN_700)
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


def money(x):
    return f"₦{float(x or 0):,.2f}"


def short_id(x):
    return str(x or '')[:8]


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


def tabbed_app(page, title, tabs, logout):
    """App shell: top bar, scrolling content area and a bottom menu.
    tabs = [{'label','icon','view', 'load': optional callable, 'badge': optional callable}]
    Returns refresh_bar() so a tab can update its badge."""
    state = {'i': 0}
    body = ft.Container(expand=True, padding=16)
    bar = ft.Row(spacing=0)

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
        body.content = tabs[i]['view']
        draw_bar()
        page.update()
        if tabs[i].get('load'):
            tabs[i]['load']()

    page.controls.clear()
    page.appbar = ft.AppBar(
        title=ft.Text(title, weight=ft.FontWeight.BOLD, color=WHITE),
        bgcolor=NAVY,
        actions=[ft.IconButton(ft.Icons.LOGOUT, tooltip='Sign out', icon_color=WHITE,
                               on_click=lambda e: logout())],
    )
    page.add(ft.Column([body, ft.Divider(height=1), ft.Container(content=bar, bgcolor=WHITE)],
                       expand=True, spacing=0))
    select(0)
    return refresh_bar


def guarded(page, fn):
    def run(e=None):
        try:
            fn()
        except Exception as ex:
            notify(page, ex, True)
    return run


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
    card_ = ft.Container(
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
    page.add(ft.Container(content=card_, alignment=ft.Alignment.CENTER, expand=True, padding=20))
    page.update()


# ---------------------------------------------------------------- shared: orders panel
def order_card(o, can_update, on_status):
    items = o.get('pharmacy_order_items') or []
    lines = [ft.Text(f"{i.get('quantity')} × {(i.get('pharmacy_products') or {}).get('name', 'Product')}", size=13)
             for i in items]
    cust = o.get('customer') or {}
    head = [ft.Row([
        ft.Text(f"Order #{short_id(o['id'])}", weight=ft.FontWeight.BOLD, expand=True),
        pill(o.get('status', 'pending'), STATUS_COLORS.get(o.get('status'), ft.Colors.BLUE_GREY_500)),
        pill(o.get('payment_status', 'unpaid'), STATUS_COLORS.get(o.get('payment_status'), ft.Colors.BLUE_GREY_500)),
    ], spacing=6)]
    if cust:
        head.append(ft.Text(f"{cust.get('full_name') or 'Customer'} · {cust.get('phone') or 'no phone'}",
                            size=12, color=MUTED))
    body = head + lines + [
        ft.Text(f"{money(o.get('total_amount'))} · {str(o.get('created_at') or '')[:10]}",
                weight=ft.FontWeight.BOLD, color=BLUE),
        ft.Text(o.get('delivery_address') or '', size=12, color=MUTED),
    ]
    if can_update and NEXT_STATUS.get(o.get('status')):
        body.append(ft.Row([
            (primary_button if nxt != 'cancelled' else outline_button)(
                label, lambda e, oid=o['id'], s=nxt: on_status(oid, s))
            for label, nxt in NEXT_STATUS[o['status']]
        ], wrap=True, spacing=8))
    return card(ft.Column(body, spacing=6))


def orders_panel(page, pharmacy, can_update):
    listing = ft.Column(spacing=10)

    def load(e=None):
        try:
            listing.controls = [order_card(o, can_update, change) for o in pharmacy.all_orders()] or \
                               [empty_state(ft.Icons.RECEIPT_LONG, 'No orders yet.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    def change(order_id, status):
        try:
            pharmacy.update_order_status(order_id, status)
            notify(page, f'Order marked {status}.')
            load()
        except Exception as ex:
            notify(page, ex, True)

    view = tab_view(
        ft.Row([heading('Orders'), ft.IconButton(ft.Icons.REFRESH, on_click=load)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        listing)
    return view, load


# ---------------------------------------------------------------- customer
def customer_home(page, user, pharmacy, ai, logout):
    cart = {}
    nav = []

    def bump():
        if nav:
            nav[0]()

    # ---- Shop
    search = ft.TextField(hint_text='Search medicines & health products', prefix_icon=ft.Icons.SEARCH,
                          expand=True, border_radius=12, on_submit=lambda e: load_products())
    products_view = ft.Column(spacing=10)

    def add_product(p):
        stock = int(p.get('stock_quantity') or 0)
        item = cart.setdefault(p['id'], {'name': p['name'], 'price': float(p['price']), 'qty': 0, 'stock': stock})
        if item['qty'] >= stock:
            notify(page, f"Only {stock} of {p['name']} available.", True)
            return
        item['qty'] += 1
        refresh_cart()
        notify(page, f"Added {p['name']} to cart.")

    def load_products(e=None):
        try:
            cards = []
            for p in pharmacy.products(search.value or ''):
                stock = int(p.get('stock_quantity') or 0)
                rx = bool(p.get('requires_prescription'))
                tags = [pill(f'{stock} in stock' if stock else 'Out of stock',
                             ft.Colors.GREEN_700 if stock > 5 else (ft.Colors.ORANGE_700 if stock else ft.Colors.RED_700))]
                if rx:
                    tags.append(pill('Prescription', ft.Colors.PURPLE_600))
                cards.append(card(ft.Row([
                    ft.Container(ft.Icon(ft.Icons.MEDICATION, color=BLUE, size=28), bgcolor='#E3F0FA',
                                 border_radius=12, padding=12),
                    ft.Column([
                        ft.Text(p['name'], weight=ft.FontWeight.BOLD),
                        ft.Text(p.get('description') or '', size=12, color=MUTED, max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(money(p['price']), weight=ft.FontWeight.BOLD, color=BLUE),
                        ft.Row(tags, spacing=6, wrap=True),
                        ft.Text('Prescription items are not available for online checkout yet.', size=11, color=MUTED,
                                visible=rx),
                    ], expand=True, spacing=3),
                    ft.IconButton(ft.Icons.ADD_SHOPPING_CART, icon_color=BLUE,
                                  disabled=stock < 1 or rx,
                                  on_click=lambda e, item=p: add_product(item)),
                ], vertical_alignment=ft.CrossAxisAlignment.START, spacing=10)))
            products_view.controls = cards or [empty_state(ft.Icons.SEARCH_OFF, 'No products found.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    first = (user.get('full_name') or 'there').split(' ')[0]
    shop_view = tab_view(
        heading(f'Hi {first} 👋', 22),
        ft.Text('What do you need today?', color=MUTED),
        ft.Row([search, ft.IconButton(ft.Icons.SEARCH, icon_color=BLUE, on_click=load_products)]),
        products_view)

    # ---- Cart
    cart_list = ft.Column(spacing=8)
    total_text = ft.Text('', size=18, weight=ft.FontWeight.BOLD, color=NAVY)
    address = ft.TextField(label='Delivery address', multiline=True, min_lines=2, border_radius=12)
    notes = ft.TextField(label='Order notes (optional)', multiline=True, border_radius=12)
    place_btn = primary_button('Place order', lambda e: checkout(), disabled=True)

    def cart_total():
        return sum(i['price'] * i['qty'] for i in cart.values())

    def change_qty(pid, delta):
        item = cart.get(pid)
        if not item:
            return
        item['qty'] = min(item['qty'] + delta, item['stock'], 100)
        if item['qty'] < 1:
            del cart[pid]
        refresh_cart()

    def refresh_cart():
        rows = []
        for pid, i in cart.items():
            rows.append(card(ft.Row([
                ft.Column([ft.Text(i['name'], weight=ft.FontWeight.BOLD),
                           ft.Text(f"{money(i['price'])} each · {money(i['price'] * i['qty'])}", size=12, color=MUTED)],
                          expand=True, spacing=2),
                ft.IconButton(ft.Icons.REMOVE_CIRCLE_OUTLINE, on_click=lambda e, p=pid: change_qty(p, -1)),
                ft.Text(str(i['qty']), weight=ft.FontWeight.BOLD),
                ft.IconButton(ft.Icons.ADD_CIRCLE_OUTLINE, on_click=lambda e, p=pid: change_qty(p, 1)),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))
        cart_list.controls = rows or [empty_state(ft.Icons.SHOPPING_CART_OUTLINED, 'Your cart is empty.\nAdd items from the Shop tab.')]
        total_text.value = f'Total: {money(cart_total())}' if cart else ''
        place_btn.disabled = not cart
        bump()
        page.update()

    def checkout():
        try:
            items = [{'product_id': k, 'quantity': v['qty']} for k, v in cart.items()]
            order = pharmacy.create_order(items, address.value or '', notes.value or '')
            cart.clear()
            address.value = ''
            notes.value = ''
            refresh_cart()
            load_products()
            notify(page, f"Order #{short_id(order.get('id'))} placed. Payment is currently unpaid.")
        except Exception as ex:
            notify(page, ex, True)

    cart_view = tab_view(heading('Your cart'), cart_list, total_text, address, notes, place_btn)

    # ---- Orders
    orders_list = ft.Column(spacing=10)

    def load_orders(e=None):
        try:
            orders_list.controls = [order_card(o, False, None) for o in pharmacy.customer_orders(user['id'])] or \
                                   [empty_state(ft.Icons.RECEIPT_LONG, 'No orders yet.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    orders_view = tab_view(
        ft.Row([heading('My orders'), ft.IconButton(ft.Icons.REFRESH, on_click=load_orders)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        orders_list)

    # ---- Care: prescriptions + diagnostics
    services_list = ft.Column(spacing=10)

    def book_dialog(service):
        when = ft.TextField(label='Preferred date (YYYY-MM-DD)', value=date.today().isoformat())
        where = ft.TextField(label='Location / address')
        note = ft.TextField(label='Notes (optional)', multiline=True)
        err = ft.Text('', color=ft.Colors.RED_700, size=12)

        def submit(e):
            try:
                pharmacy.book_diagnostic(user['id'], service['id'], when.value or '', where.value or '', note.value or '')
            except Exception as ex:
                err.value = str(ex)
                page.update()
                return
            close_dialog(page, dlg)
            notify(page, 'Booking request sent. The pharmacy will contact you.')

        dlg = ft.AlertDialog(
            modal=True, title=ft.Text(f"Book: {service['name']}"),
            content=ft.Column([when, where, note, err], tight=True, width=320),
            actions=[text_button('Cancel', lambda e: close_dialog(page, dlg)), primary_button('Request booking', submit)])
        open_dialog(page, dlg)

    def load_services(e=None):
        try:
            rows = []
            for s in pharmacy.diagnostic_services():
                rows.append(card(ft.Row([
                    ft.Column([ft.Text(s['name'], weight=ft.FontWeight.BOLD),
                               ft.Text(s.get('description') or '', size=12, color=MUTED),
                               ft.Text(money(s.get('price')), weight=ft.FontWeight.BOLD, color=BLUE)],
                              expand=True, spacing=3),
                    outline_button('Book', lambda e, x=s: book_dialog(x)),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))
            services_list.controls = rows or [empty_state(ft.Icons.BIOTECH, 'No diagnostic services listed yet.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    care_view = tab_view(
        heading('Prescriptions'),
        card(ft.Column([
            ft.Row([ft.Icon(ft.Icons.UPLOAD_FILE, color=BLUE), ft.Text('Prescription upload', weight=ft.FontWeight.BOLD)]),
            ft.Text('Secure photo/PDF upload from your phone is coming soon. Until then, '
                    'contact the pharmacy to submit a prescription.', size=13, color=MUTED),
        ], spacing=6)),
        heading('Diagnostic services'),
        services_list)

    # ---- Ask
    question = ft.TextField(label='Ask a general health question', multiline=True, min_lines=3, border_radius=12)
    answer = ft.Text(selectable=True)
    answer_card = card(answer, visible=False)

    def ask(e):
        try:
            answer_card.visible = True
            answer.value = 'Thinking…'
            page.update()
            answer.value = ai.ask(question.value or '')
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    ask_view = tab_view(
        heading('Health information'),
        ft.Text('General education only. This assistant cannot diagnose or prescribe.', size=12, color=MUTED),
        question, primary_button('Ask', ask), answer_card,
        ft.Text('For urgent symptoms, seek care from a licensed healthcare professional.', size=11, color=MUTED))

    tabs = [
        {'label': 'Shop', 'icon': ft.Icons.STOREFRONT, 'view': shop_view, 'load': load_products},
        {'label': 'Cart', 'icon': ft.Icons.SHOPPING_CART, 'view': cart_view, 'load': refresh_cart,
         'badge': lambda: sum(i['qty'] for i in cart.values())},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders},
        {'label': 'Care', 'icon': ft.Icons.MEDICAL_SERVICES, 'view': care_view, 'load': load_services},
        {'label': 'Ask', 'icon': ft.Icons.SMART_TOY, 'view': ask_view},
    ]
    nav.append(tabbed_app(page, 'RescueJah Pharmacy', tabs, logout))


# ---------------------------------------------------------------- pharmacist
def pharmacist_dashboard(page, user, pharmacy, logout):
    queue = ft.Column(spacing=10)

    def refresh(e=None):
        try:
            queue.controls.clear()
            for item in pharmacy.pharmacist_queue():
                queue.controls.append(rx_card(item))
            if not queue.controls:
                queue.controls.append(empty_state(ft.Icons.TASK_ALT, 'No pending prescriptions.'))
            page.update()
        except Exception as ex:
            notify(page, ex, True)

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
            ft.Text(f"{customer.get('full_name') or 'Customer'} · {customer.get('phone') or 'no phone'}", size=12, color=MUTED),
            ft.Text(str(item.get('created_at') or '')[:10], size=12, color=MUTED),
            doc_slot, outline_button('View document', open_doc), note,
            ft.Row([primary_button('Approve', lambda e: review('approved')),
                    outline_button('Reject', lambda e: review('rejected'))], spacing=8),
        ], spacing=6))

    queue_view = tab_view(
        ft.Row([heading('Prescription queue'), ft.IconButton(ft.Icons.REFRESH, on_click=refresh)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        ft.Text('Only verified, licensed pharmacists should approve or reject prescriptions.', size=12, color=MUTED),
        queue)
    orders_view, load_orders = orders_panel(page, pharmacy, can_update=True)
    tabbed_app(page, 'Pharmacist workspace', [
        {'label': 'Prescriptions', 'icon': ft.Icons.ASSIGNMENT, 'view': queue_view, 'load': refresh},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders},
    ], logout)


# ---------------------------------------------------------------- admin
def admin_dashboard(page, user, pharmacy, logout):
    # ---- Overview
    stats = ft.Row(wrap=True, spacing=12, run_spacing=12)
    low_list = ft.Column(spacing=8)

    def stat(label, value, icon, color):
        return ft.Container(
            width=155, padding=14, bgcolor=WHITE, border_radius=14,
            content=ft.Column([ft.Icon(icon, color=color, size=26),
                               ft.Text(str(value), size=22, weight=ft.FontWeight.BOLD, color=NAVY),
                               ft.Text(label, size=12, color=MUTED)], spacing=4))

    def load_overview(e=None):
        try:
            d = pharmacy.admin_summary()
            stats.controls = [
                stat('Total orders', d['orders'], ft.Icons.RECEIPT_LONG, BLUE),
                stat('Pending orders', d['pending'], ft.Icons.PENDING_ACTIONS, ft.Colors.ORANGE_700),
                stat('Paid order value', money(d['revenue']), ft.Icons.PAYMENTS, ft.Colors.GREEN_700),
                stat('Low-stock products', d['low_stock'], ft.Icons.WARNING_AMBER, ft.Colors.RED_700),
            ]
            low = sorted([p for p in pharmacy.admin_products() if p.get('is_active')],
                         key=lambda p: int(p.get('stock_quantity') or 0))[:5]
            low_list.controls = [card(ft.Row([
                ft.Text(p['name'], expand=True), pill(f"{p.get('stock_quantity', 0)} left",
                                                       ft.Colors.RED_700 if int(p.get('stock_quantity') or 0) <= 5 else ft.Colors.GREEN_700)
            ])) for p in low] or [ft.Text('No products yet.', color=MUTED)]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    overview_view = tab_view(
        ft.Row([heading('Overview'), ft.IconButton(ft.Icons.REFRESH, on_click=load_overview)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        stats, heading('Lowest stock', 16), low_list)

    # ---- Products
    products = ft.Column(spacing=10)

    def product_dialog(p=None):
        name = ft.TextField(label='Product name', value=(p or {}).get('name', ''))
        desc = ft.TextField(label='Description', value=(p or {}).get('description') or '', multiline=True, min_lines=2)
        price = ft.TextField(label='Price (₦)', value=str(p['price']) if p else '', keyboard_type=ft.KeyboardType.NUMBER)
        stock = ft.TextField(label='Stock quantity', value=str(p['stock_quantity']) if p else '0',
                             keyboard_type=ft.KeyboardType.NUMBER)
        rx = ft.Switch(label='Requires prescription', value=bool(p and p.get('requires_prescription')))
        active = ft.Switch(label='Active (visible to customers)', value=True if not p else bool(p.get('is_active')))
        err = ft.Text('', color=ft.Colors.RED_700, size=12)

        def save(e):
            try:
                pharmacy.save_product({
                    'name': name.value, 'description': desc.value, 'price': price.value,
                    'stock_quantity': stock.value, 'requires_prescription': rx.value, 'is_active': active.value,
                }, p['id'] if p else None)
            except Exception as ex:
                err.value = str(ex)
                page.update()
                return
            close_dialog(page, dlg)
            notify(page, 'Product saved.')
            load_products()

        dlg = ft.AlertDialog(
            modal=True, title=ft.Text('Edit product' if p else 'Add product'),
            content=ft.Column([name, desc, price, stock, rx, active, err], tight=True, width=340, scroll=ft.ScrollMode.AUTO),
            actions=[text_button('Cancel', lambda e: close_dialog(page, dlg)), primary_button('Save', save)])
        open_dialog(page, dlg)

    def load_products(e=None):
        try:
            rows = []
            for p in pharmacy.admin_products():
                tags = [pill('Active' if p.get('is_active') else 'Inactive',
                             ft.Colors.GREEN_700 if p.get('is_active') else ft.Colors.BLUE_GREY_500)]
                if p.get('requires_prescription'):
                    tags.append(pill('Prescription', ft.Colors.PURPLE_600))
                rows.append(card(ft.Row([
                    ft.Column([ft.Text(p['name'], weight=ft.FontWeight.BOLD),
                               ft.Text(f"{money(p['price'])} · Stock {p.get('stock_quantity', 0)}", size=12, color=MUTED),
                               ft.Row(tags, spacing=6)], expand=True, spacing=3),
                    ft.IconButton(ft.Icons.EDIT, icon_color=BLUE, on_click=lambda e, x=p: product_dialog(x)),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))
            products.controls = rows or [empty_state(ft.Icons.INVENTORY_2, 'No products yet. Tap + to add one.')]
            page.update()
        except Exception as ex:
            notify(page, ex, True)

    products_view = tab_view(
        ft.Row([heading('Products'),
                primary_button('Add product', lambda e: product_dialog(), icon=ft.Icons.ADD)],
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        products)

    # ---- Orders
    orders_view, load_orders = orders_panel(page, pharmacy, can_update=True)

    tabbed_app(page, 'Pharmacy admin', [
        {'label': 'Overview', 'icon': ft.Icons.DASHBOARD, 'view': overview_view, 'load': load_overview},
        {'label': 'Products', 'icon': ft.Icons.INVENTORY_2, 'view': products_view, 'load': load_products},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders},
    ], logout)
