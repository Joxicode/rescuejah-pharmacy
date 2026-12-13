import flet as ft

from ui import (BLUE, MUTED, NAVY, WHITE, WHITE70, STATUS_COLORS, ChipBar, bubble, build_shell, card,
                close_dialog, empty_state, fmt_dt, heading, menu_tile, money, notify, open_dialog, order_card,
                outline_button, pill, primary_button, short_id, stat_card, tab_view, text_button)

# (button label, next status) for each current status
NEXT_STATUS = {
    'pending': [('Confirm', 'confirmed'), ('Cancel', 'cancelled')],
    'confirmed': [('Start processing', 'processing'), ('Cancel', 'cancelled')],
    'processing': [('Mark ready', 'ready')],
    'ready': [('Dispatch', 'shipped')],
    'shipped': [('Mark delivered', 'delivered')],
    'dispatched': [('Mark delivered', 'delivered')],   # older orders
}
CLOSED = ('delivered', 'cancelled')
NEXT_BOOKING = {
    'requested': [('Confirm', 'confirmed'), ('Decline', 'cancelled')],
    'confirmed': [('Mark completed', 'completed'), ('Cancel', 'cancelled')],
}


def admin_dashboard(page, user, pharmacy, logout, auth=None):
    uid = user['id']
    S = {}

    def shell():
        return S['shell']

    def guard(fn):
        def run(e=None):
            try:
                return fn(e)
            except Exception as ex:
                notify(page, str(ex), True)
        return run

    def load_counts():
        try:
            shell().set_badge('support', pharmacy.unread_support_admin())
            page.update()
        except Exception:
            pass

    # ============================================================ DASHBOARD
    dash = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def go_orders(index=0):
        shell().select(1)
        orders_bar.pick(index)

    @guard
    def load_dashboard(e=None):
        raw = pharmacy.admin_summary()
        d = {k: raw.get(k, 0) for k in
             ('orders', 'pending', 'revenue', 'customers', 'pending_payments', 'unread_support', 'low_stock',
              'new_bookings')}

        pay_stat = stat_card('Payments to confirm', d['pending_payments'], ft.Icons.PAYMENTS, ft.Colors.ORANGE_700)
        pay_stat.on_click = lambda ev: go_orders(1)
        book_stat = stat_card('New bookings', d['new_bookings'], ft.Icons.BIOTECH, ft.Colors.TEAL_700)
        book_stat.on_click = lambda ev: go_orders(2)
        msg_stat = stat_card('Unread messages', d['unread_support'], ft.Icons.SUPPORT_AGENT, ft.Colors.PURPLE_600)
        msg_stat.on_click = lambda ev: open_inbox()
        recent = [order_card(o) for o in pharmacy.all_orders(limit=5)]
        first = (user.get('full_name') or 'Admin').split(' ')[0]

        dash.controls = [
            ft.Container(
                content=ft.Column([
                    ft.Text('Business overview', size=20, weight=ft.FontWeight.BOLD, color=WHITE),
                    ft.Text(f'Welcome back, {first}', color=WHITE70)], spacing=4),
                bgcolor=NAVY, padding=20, border_radius=18),
            ft.Row([
                stat_card('Total orders', d['orders'], ft.Icons.RECEIPT_LONG, BLUE),
                stat_card('Pending orders', d['pending'], ft.Icons.PENDING_ACTIONS, ft.Colors.ORANGE_700),
                stat_card('Paid revenue', money(d['revenue']), ft.Icons.ACCOUNT_BALANCE_WALLET, ft.Colors.GREEN_700),
                stat_card('Customers', d['customers'], ft.Icons.PEOPLE, BLUE),
                pay_stat, book_stat, msg_stat,
                stat_card('Low-stock items', d['low_stock'], ft.Icons.WARNING_AMBER, ft.Colors.RED_700),
            ], wrap=True, spacing=12, run_spacing=12),
            ft.Row([heading('Recent orders', 16), text_button('See all', lambda ev: go_orders(0))],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            *(recent or [empty_state(ft.Icons.RECEIPT_LONG, 'No orders yet.')]),
        ]
        page.update()
        load_counts()

    # ============================================================ ORDERS + PAYMENTS
    orders_list = ft.Column(spacing=10)
    payments_list = ft.Column(spacing=10)

    def change_status(order_id, status):
        try:
            pharmacy.update_order_status(order_id, status)
            notify(page, f"Order marked {status.replace('_', ' ')}.")
            load_orders()
        except Exception as ex:
            notify(page, str(ex), True)

    def status_buttons(order):
        buttons = []
        for label, nxt in NEXT_STATUS.get(order.get('status'), []):
            make = primary_button if nxt != 'cancelled' else outline_button
            buttons.append(make(label, lambda ev, oid=order['id'], s=nxt: change_status(oid, s)))
        return buttons

    @guard
    def load_orders(e=None):
        rows = [order_card(o, status_buttons(o)) for o in pharmacy.all_orders()
                if o.get('status') not in CLOSED]
        orders_list.controls = rows or [empty_state(ft.Icons.RECEIPT_LONG, 'No active orders.')]
        page.update()

    def review_payment(payment, confirm, note=''):
        try:
            pharmacy.review_payment(payment['id'], confirm, note)
            notify(page, 'Payment confirmed.' if confirm else 'Payment rejected.')
            load_payments()
            load_counts()
        except Exception as ex:
            notify(page, str(ex), True)

    def reject_payment_dialog(payment):
        reason = ft.TextField(label='Reason shown to customer', multiline=True, min_lines=2)

        def reject(ev):
            close_dialog(page, dialog)
            review_payment(payment, False, reason.value or '')

        dialog = ft.AlertDialog(
            modal=True, title=ft.Text('Reject payment'),
            content=ft.Column([reason], tight=True, width=320),
            actions=[text_button('Cancel', lambda ev: close_dialog(page, dialog)),
                     primary_button('Reject', reject)])
        open_dialog(page, dialog)

    def payment_card(payment, with_actions=True):
        customer = payment.get('customer') or {}
        order_id = payment.get('order_id') or (payment.get('pharmacy_orders') or {}).get('id') or ''
        status = payment.get('status') or 'unknown'
        status_key = {'pending': 'verifying'}.get(status, status)
        body = [
            ft.Row([ft.Text(money(payment.get('amount')), weight=ft.FontWeight.BOLD, size=16, expand=True),
                    pill(status.replace('_', ' '), STATUS_COLORS.get(status_key, BLUE))]),
            ft.Text(f"{customer.get('full_name') or 'Customer'} · {customer.get('phone') or 'No phone'}",
                    size=12, color=MUTED),
            ft.Text(f"Order #{short_id(order_id)} · Narration RJ-{short_id(order_id).upper()}", size=12),
            ft.Text(f"Paid from: {payment.get('payer_name') or '-'}"
                    + (f" · Ref: {payment.get('reference')}" if payment.get('reference') else ''), size=12),
            ft.Text(fmt_dt(payment.get('created_at')), size=11, color=MUTED),
            ft.Text(f"Note: {payment.get('admin_note')}", size=12, color=MUTED,
                    visible=bool(payment.get('admin_note'))),
        ]
        if status == 'pending' and with_actions:
            body.append(ft.Row([
                primary_button('Confirm payment', lambda ev, p=payment: review_payment(p, True)),
                outline_button('Reject', lambda ev, p=payment: reject_payment_dialog(p)),
            ], wrap=True, spacing=8))
        return card(ft.Column(body, spacing=4))

    @guard
    def load_payments(e=None):
        payments = pharmacy.all_payments()
        payments.sort(key=lambda p: p.get('status') != 'pending')   # pending first
        payments_list.controls = [payment_card(p) for p in payments] or \
                                 [empty_state(ft.Icons.PAYMENTS, 'No payments submitted yet.')]
        page.update()

    # ---- diagnostic bookings
    bookings_list = ft.Column(spacing=10)

    def change_booking(booking_id, status):
        try:
            pharmacy.update_booking_status(booking_id, status)
            notify(page, f'Booking marked {status}.')
            load_bookings()
            load_counts()
        except Exception as ex:
            notify(page, str(ex), True)

    def booking_card(b):
        customer = b.get('customer') or {}
        service = (b.get('pharmacy_diagnostic_services') or {}).get('name') or 'Diagnostic service'
        status = b.get('status') or 'requested'
        body = [
            ft.Row([ft.Text(service, weight=ft.FontWeight.BOLD, expand=True),
                    pill(status, STATUS_COLORS.get(status, BLUE))]),
            ft.Text(f"{customer.get('full_name') or 'Customer'} · {customer.get('phone') or 'No phone'}",
                    size=12, color=MUTED),
            ft.Text(f"Preferred date: {b.get('preferred_date') or '-'}", size=13),
            ft.Text(f"Location: {b.get('location') or '-'}", size=12),
            ft.Text(f"Notes: {b.get('notes')}", size=12, color=MUTED, visible=bool(b.get('notes'))),
            ft.Text(f"Requested {fmt_dt(b.get('created_at'))}", size=11, color=MUTED),
        ]
        buttons = []
        for label, nxt in NEXT_BOOKING.get(status, []):
            make = primary_button if nxt not in ('cancelled',) else outline_button
            buttons.append(make(label, lambda ev, bid=b['id'], s=nxt: change_booking(bid, s)))
        if buttons:
            body.append(ft.Row(buttons, wrap=True, spacing=8))
        return card(ft.Column(body, spacing=4))

    @guard
    def load_bookings(e=None):
        rows = pharmacy.all_bookings()
        rows.sort(key=lambda b: b.get('status') != 'requested')   # new requests first
        bookings_list.controls = [booking_card(b) for b in rows] or \
                                 [empty_state(ft.Icons.BIOTECH, 'No diagnostic bookings yet.')]
        page.update()

    orders_body = ft.Container(content=tab_view(orders_list), expand=True)

    def show_orders(index):
        orders_body.content = tab_view([orders_list, payments_list, bookings_list][index])
        page.update()
        [load_orders, load_payments, load_bookings][index]()

    orders_bar = ChipBar(page, ['Active orders', 'Payments', 'Bookings'], show_orders)
    orders_view = ft.Column([orders_bar.control, orders_body], expand=True, spacing=10)

    def load_orders_tab():
        show_orders(orders_bar.index)

    # ============================================================ PRODUCTS
    products_col = ft.Column(spacing=10)
    cache = {'products': []}
    product_search = ft.TextField(hint_text='Search products', prefix_icon=ft.Icons.SEARCH, expand=True,
                                  border_radius=12, on_change=lambda ev: render_products())

    def product_dialog(product=None):
        product = product or {}
        name = ft.TextField(label='Product name', value=product.get('name', ''))
        description = ft.TextField(label='Description', value=product.get('description') or '',
                                   multiline=True, min_lines=2)
        price = ft.TextField(label='Price (₦)', value=str(product.get('price') or ''),
                             keyboard_type=ft.KeyboardType.NUMBER)
        stock = ft.TextField(label='Stock quantity', value=str(product.get('stock_quantity') or 0),
                             keyboard_type=ft.KeyboardType.NUMBER)
        prescription = ft.Switch(label='Requires prescription', value=bool(product.get('requires_prescription')))
        active = ft.Switch(label='Active (visible to customers)',
                           value=bool(product.get('is_active')) if product else True)
        error = ft.Text('', color=ft.Colors.RED_700, size=12)

        def save(ev):
            try:
                pharmacy.save_product({
                    'name': name.value, 'description': description.value, 'price': price.value,
                    'stock_quantity': stock.value, 'requires_prescription': prescription.value,
                    'is_active': active.value}, product.get('id'))
            except Exception as ex:
                error.value = str(ex)
                page.update()
                return
            close_dialog(page, dialog)
            notify(page, 'Product saved.')
            load_products()

        dialog = ft.AlertDialog(
            modal=True, title=ft.Text('Edit product' if product else 'Add product'),
            content=ft.Column([name, description, price, stock, prescription, active, error],
                              tight=True, width=340, scroll=ft.ScrollMode.AUTO),
            actions=[text_button('Cancel', lambda ev: close_dialog(page, dialog)), primary_button('Save', save)])
        open_dialog(page, dialog)

    def render_products():
        term = (product_search.value or '').strip().lower()
        rows = []
        for p in cache['products']:
            if term and term not in (p.get('name') or '').lower():
                continue
            tags = [pill('Active' if p.get('is_active') else 'Inactive',
                         ft.Colors.GREEN_700 if p.get('is_active') else ft.Colors.BLUE_GREY_500)]
            if p.get('requires_prescription'):
                tags.append(pill('Prescription', ft.Colors.PURPLE_600))
            if int(p.get('stock_quantity') or 0) <= 5:
                tags.append(pill('Low stock', ft.Colors.RED_700))
            rows.append(card(ft.Row([
                ft.Column([ft.Text(p.get('name') or 'Product', weight=ft.FontWeight.BOLD),
                           ft.Text(f"{money(p.get('price'))} · Stock {p.get('stock_quantity', 0)}", size=12, color=MUTED),
                           ft.Row(tags, spacing=6, wrap=True)], expand=True, spacing=3),
                ft.IconButton(ft.Icons.EDIT, icon_color=BLUE, on_click=lambda ev, x=p: product_dialog(x)),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))
        products_col.controls = rows or [empty_state(ft.Icons.INVENTORY_2, 'No products found.')]
        page.update()

    @guard
    def load_products(e=None):
        cache['products'] = pharmacy.admin_products()
        render_products()

    products_view = tab_view(
        ft.Row([product_search, primary_button('Add', lambda ev: product_dialog(), icon=ft.Icons.ADD)]),
        products_col)

    # ============================================================ CUSTOMERS
    customers_col = ft.Column(spacing=10)
    customer_cache = {'rows': []}
    customer_search = ft.TextField(hint_text='Search customers', prefix_icon=ft.Icons.SEARCH, border_radius=12,
                                   on_change=lambda ev: render_customers())

    def customer_dialog(c):
        def message(ev):
            close_dialog(page, dialog)
            open_thread(c['id'], c.get('full_name') or 'Customer')

        def notify_one(ev):
            close_dialog(page, dialog)
            send_notification_dialog(c['id'], c.get('full_name') or 'Customer')

        dialog = ft.AlertDialog(
            modal=True, title=ft.Text(c.get('full_name') or 'Customer'),
            content=ft.Column([
                ft.Text(f"Phone: {c.get('phone') or '-'}"),
                ft.Text(f"Address: {c.get('address') or '-'}"),
                ft.Text(f"Orders: {c.get('orders', 0)} · Paid: {money(c.get('spent'))}"),
            ], tight=True, width=320),
            actions=[text_button('Close', lambda ev: close_dialog(page, dialog)),
                     outline_button('Notify', notify_one), primary_button('Message', message)])
        open_dialog(page, dialog)

    def render_customers():
        term = (customer_search.value or '').strip().lower()
        rows = []
        for c in customer_cache['rows']:
            if term and term not in f"{c.get('full_name') or ''} {c.get('phone') or ''}".lower():
                continue
            initial = (c.get('full_name') or 'C')[:1].upper()
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Container(ft.Text(initial, color=WHITE, weight=ft.FontWeight.BOLD), bgcolor=BLUE,
                                 width=42, height=42, border_radius=21, alignment=ft.Alignment.CENTER),
                    ft.Column([ft.Text(c.get('full_name') or 'Customer', weight=ft.FontWeight.BOLD),
                               ft.Text(f"{c.get('phone') or 'No phone'} · {c.get('orders', 0)} orders · "
                                       f"{money(c.get('spent'))}", size=12, color=MUTED)], expand=True, spacing=2),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.BLUE_GREY_300),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
                padding=12, bgcolor=WHITE, border_radius=14, on_click=lambda ev, x=c: customer_dialog(x)))
        customers_col.controls = rows or [empty_state(ft.Icons.PEOPLE_OUTLINE, 'No customers found.')]
        page.update()

    @guard
    def load_customers(e=None):
        customer_cache['rows'] = pharmacy.customers()
        render_customers()

    customers_view = tab_view(customer_search, customers_col)

    # ============================================================ NOTIFICATIONS (admin -> customers)
    def send_notification_dialog(customer_id=None, name=''):
        title = ft.TextField(label='Title')
        body = ft.TextField(label='Message', multiline=True, min_lines=3)
        error = ft.Text('', color=ft.Colors.RED_700, size=12)

        def send(ev):
            try:
                count = pharmacy.send_notification(title.value or '', body.value or '', customer_id)
            except Exception as ex:
                error.value = str(ex)
                page.update()
                return
            close_dialog(page, dialog)
            notify(page, f'Notification sent to {count} customer(s).')

        dialog = ft.AlertDialog(
            modal=True, title=ft.Text(f'Notify {name}' if customer_id else 'Notify all customers'),
            content=ft.Column([title, body, error], tight=True, width=320),
            actions=[text_button('Cancel', lambda ev: close_dialog(page, dialog)), primary_button('Send', send)])
        open_dialog(page, dialog)

    # ============================================================ SUPPORT INBOX + CHAT
    inbox_list = ft.Column(spacing=8)

    @guard
    def load_inbox(e=None):
        rows = []
        for t in pharmacy.support_threads():
            cid, name = t.get('customer_id'), t.get('name') or 'Customer'
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Column([ft.Text(name, weight=ft.FontWeight.BOLD),
                               ft.Text(t.get('last_body') or '', size=12, color=MUTED, max_lines=1,
                                       overflow=ft.TextOverflow.ELLIPSIS),
                               ft.Text(fmt_dt(t.get('last_at')), size=10, color=MUTED)], expand=True, spacing=2),
                    pill(f"{t.get('unread', 0)} new", ft.Colors.RED_700) if t.get('unread') else ft.Container(),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=12, bgcolor=WHITE, border_radius=14,
                on_click=lambda ev, c=cid, n=name: open_thread(c, n)))
        inbox_list.controls = rows or [empty_state(ft.Icons.SUPPORT_AGENT, 'No support conversations yet.')]
        page.update()
        load_counts()

    inbox_view = tab_view(
        ft.Row([ft.Text('Customer conversations', color=MUTED, expand=True),
                ft.IconButton(ft.Icons.REFRESH, on_click=load_inbox)]),
        inbox_list)

    def open_inbox():
        shell().open_page('Support inbox', inbox_view, load_inbox)

    def open_thread(customer_id, name):
        chat = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True, auto_scroll=True)
        box = ft.TextField(hint_text='Type your reply…', expand=True, border_radius=20)

        def load(e=None):
            try:
                msgs = pharmacy.support_messages(customer_id)
                chat.controls = [bubble(m.get('body') or '', m.get('sender_role') == 'admin', fmt_dt(m.get('created_at')))
                                 for m in msgs] or [empty_state(ft.Icons.CHAT_BUBBLE_OUTLINE, 'No messages yet.')]
                if any(m.get('sender_role') == 'customer' and not m.get('is_read') for m in msgs):
                    pharmacy.mark_thread_read_admin(customer_id)
                    load_counts()
                page.update()
            except Exception as ex:
                notify(page, str(ex), True)

        def send(e=None):
            try:
                text = (box.value or '').strip()
                if not text:
                    return
                pharmacy.admin_reply(customer_id, text, uid)
                box.value = ''
                load()
            except Exception as ex:
                notify(page, str(ex), True)

        box.on_submit = send
        shell().open_page(name, ft.Column([
            ft.Row([text_button('← All conversations', lambda ev: open_inbox()),
                    ft.IconButton(ft.Icons.REFRESH, on_click=load)],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            chat,
            ft.Row([box, ft.IconButton(ft.Icons.SEND, icon_color=BLUE, on_click=send)]),
        ], expand=True, spacing=6), load)

    # ============================================================ HISTORY
    def open_history():
        listing = ft.Column(spacing=10)

        def load(e=None):
            try:
                if history_bar.index == 0:
                    rows = [order_card(o) for o in pharmacy.all_orders(limit=200) if o.get('status') in CLOSED]
                    empty = 'No completed or cancelled orders yet.'
                else:
                    rows = [payment_card(p, False) for p in pharmacy.all_payments(limit=200)
                            if p.get('status') != 'pending']
                    empty = 'No reviewed payments yet.'
                listing.controls = rows or [empty_state(ft.Icons.HISTORY, empty)]
                page.update()
            except Exception as ex:
                notify(page, str(ex), True)

        history_bar = ChipBar(page, ['Closed orders', 'Payments'], load)
        shell().open_page('History', ft.Column([history_bar.control, tab_view(listing)],
                                               expand=True, spacing=10), load)

    # ============================================================ ADMIN PROFILE
    def open_profile():
        name = ft.TextField(label='Full name', value=user.get('full_name') or '', border_radius=12)
        phone = ft.TextField(label='Phone', value=user.get('phone') or '', border_radius=12)
        new_password = ft.TextField(label='New password (minimum 8 characters)', password=True,
                                    can_reveal_password=True, border_radius=12)

        def save_profile(ev):
            try:
                row = pharmacy.update_profile(uid, name.value or '', phone.value or '', user.get('address') or '')
                if isinstance(row, dict):
                    user.update(row)
                notify(page, 'Profile updated.')
            except Exception as ex:
                notify(page, str(ex), True)

        def change_password(ev):
            try:
                if not auth:
                    raise ValueError('Password change is unavailable.')
                auth.update_password(new_password.value or '')
                new_password.value = ''
                notify(page, 'Password changed.')
                page.update()
            except Exception as ex:
                notify(page, str(ex), True)

        shell().open_page('Admin profile', tab_view(
            card(ft.Row([
                ft.Container(ft.Text((user.get('full_name') or 'A')[:1].upper(), size=26,
                                     weight=ft.FontWeight.BOLD, color=WHITE),
                             bgcolor=NAVY, width=60, height=60, border_radius=30, alignment=ft.Alignment.CENTER),
                ft.Column([ft.Text(user.get('full_name') or 'Admin', size=18, weight=ft.FontWeight.BOLD),
                           ft.Text(getattr(auth, 'email', '') or '', size=12, color=MUTED),
                           pill('Admin', NAVY)], spacing=3, expand=True),
            ], spacing=14)),
            name, phone, primary_button('Save changes', save_profile),
            heading('Security', 16), new_password, outline_button('Change password', change_password),
            ft.Divider(),
            outline_button('Sign out', lambda ev: logout(), icon=ft.Icons.LOGOUT),
        ))

    # ============================================================ MORE
    more_view = tab_view(
        heading('More'),
        menu_tile(ft.Icons.SUPPORT_AGENT, 'Support inbox', 'Read and reply to customer messages',
                  lambda ev: open_inbox()),
        menu_tile(ft.Icons.CAMPAIGN, 'Send notification', 'Broadcast an announcement to all customers',
                  lambda ev: send_notification_dialog()),
        menu_tile(ft.Icons.HISTORY, 'History', 'Closed orders and reviewed payments', lambda ev: open_history()),
        menu_tile(ft.Icons.PERSON, 'My profile', 'Your account and password', lambda ev: open_profile()),
        ft.Divider(),
        outline_button('Sign out', lambda ev: logout(), icon=ft.Icons.LOGOUT),
    )

    # ============================================================ ASSEMBLE
    tabs = [
        {'label': 'Dashboard', 'icon': ft.Icons.DASHBOARD, 'view': dash, 'load': load_dashboard},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders_tab},
        {'label': 'Products', 'icon': ft.Icons.INVENTORY_2, 'view': products_view, 'load': load_products},
        {'label': 'Customers', 'icon': ft.Icons.PEOPLE, 'view': customers_view, 'load': load_customers},
        {'label': 'More', 'icon': ft.Icons.MENU, 'view': more_view},
    ]
    actions = [
        {'key': 'support', 'icon': ft.Icons.SUPPORT_AGENT, 'tooltip': 'Support inbox',
         'on_click': lambda ev: open_inbox()},
        {'key': 'send', 'icon': ft.Icons.CAMPAIGN, 'tooltip': 'Send notification',
         'on_click': lambda ev: send_notification_dialog()},
    ]
    S['shell'] = build_shell(page, 'Pharmacy admin', tabs, logout, actions=actions, after_nav=load_counts)
    S['shell'].select(0)
