import flet as ft

from ui import (BLUE, MUTED, NAVY, WHITE, STATUS_COLORS, ChipBar, bubble, build_shell, card, close_dialog,
                empty_state, fmt_dt, heading, menu_tile, money, notify, open_dialog, order_card, outline_button,
                pill, primary_button, short_id, stat_card, tab_view, text_button)

# (button label, next status) per current status
NEXT_STATUS = {
    'pending': [('Confirm', 'confirmed'), ('Cancel', 'cancelled')],
    'confirmed': [('Dispatch', 'dispatched'), ('Cancel', 'cancelled')],
    'dispatched': [('Mark delivered', 'delivered')],
}
CLOSED = ('delivered', 'cancelled')


def admin_dashboard(page, user, pharmacy, logout, auth=None):
    uid = user['id']
    S = {}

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
            shell().set_badge('support', pharmacy.unread_support_admin())
            page.update()
        except Exception:
            pass

    # ------------------------------------------------------------ dashboard
    dash = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)

    def go_orders(sub):
        shell().select(1)
        orders_bar.pick(sub)

    @guard
    def load_dashboard():
        d = pharmacy.admin_summary()
        pay_stat = stat_card('Payments to confirm', d['pending_payments'], ft.Icons.PAYMENTS, ft.Colors.ORANGE_700)
        pay_stat.on_click = lambda e: go_orders(1)
        msg_stat = stat_card('Unread messages', d['unread_support'], ft.Icons.SUPPORT_AGENT, ft.Colors.PURPLE_600)
        msg_stat.on_click = lambda e: open_inbox()
        recent = [order_card(o) for o in pharmacy.all_orders(limit=5)]
        dash.controls = [
            ft.Container(
                content=ft.Column([
                    ft.Text('Business overview', size=20, weight=ft.FontWeight.BOLD, color=WHITE),
                    ft.Text(f"Welcome back, {(user.get('full_name') or 'Admin').split(' ')[0]}",
                            color=ft.Colors.WHITE70)], spacing=4),
                bgcolor=NAVY, padding=20, border_radius=18),
            ft.Row([
                stat_card('Total orders', d['orders'], ft.Icons.RECEIPT_LONG, BLUE),
                stat_card('Pending orders', d['pending'], ft.Icons.PENDING_ACTIONS, ft.Colors.ORANGE_700),
                stat_card('Paid revenue', money(d['revenue']), ft.Icons.ACCOUNT_BALANCE_WALLET, ft.Colors.GREEN_700),
                stat_card('Customers', d['customers'], ft.Icons.PEOPLE, BLUE),
                pay_stat, msg_stat,
                stat_card('Low-stock items', d['low_stock'], ft.Icons.WARNING_AMBER, ft.Colors.RED_700),
            ], wrap=True, spacing=12, run_spacing=12),
            ft.Row([heading('Recent orders', 16), text_button('See all', lambda e: go_orders(0))],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            *(recent or [empty_state(ft.Icons.RECEIPT_LONG, 'No orders yet.')]),
        ]
        page.update()
        load_counts()

    # ------------------------------------------------------------ orders + payments
    orders_list = ft.Column(spacing=10)
    payments_list = ft.Column(spacing=10)

    def change_status(order_id, status):
        try:
            pharmacy.update_order_status(order_id, status)
            notify(page, f'Order marked {status}.')
            load_orders()
        except Exception as ex:
            notify(page, ex, True)

    def status_buttons(o):
        return [(primary_button if nxt != 'cancelled' else outline_button)(
            label, lambda e, oid=o['id'], s=nxt: change_status(oid, s))
            for label, nxt in NEXT_STATUS.get(o.get('status'), [])]

    @guard
    def load_orders():
        rows = [order_card(o, status_buttons(o)) for o in pharmacy.all_orders()
                if o.get('status') not in CLOSED]
        orders_list.controls = rows or [empty_state(ft.Icons.RECEIPT_LONG, 'No active orders.')]
        page.update()

    def review(payment, confirm, note=''):
        try:
            pharmacy.review_payment(payment['id'], confirm, note)
            notify(page, 'Payment confirmed.' if confirm else 'Payment rejected.')
            load_payments()
            load_counts()
        except Exception as ex:
            notify(page, ex, True)

    def reject_dialog(payment):
        note = ft.TextField(label='Reason (shown to the customer)', multiline=True)

        def go(e):
            close_dialog(page, dlg)
            review(payment, False, note.value or '')

        dlg = ft.AlertDialog(modal=True, title=ft.Text('Reject payment'), content=ft.Column([note], tight=True, width=320),
                             actions=[text_button('Cancel', lambda e: close_dialog(page, dlg)),
                                      primary_button('Reject', go)])
        open_dialog(page, dlg)

    def payment_card(p, with_actions=True):
        cust = p.get('customer') or {}
        pending = p.get('status') == 'pending'
        body = [
            ft.Row([ft.Text(money(p['amount']), weight=ft.FontWeight.BOLD, size=16, expand=True),
                    pill(p['status'], STATUS_COLORS.get({'pending': 'verifying'}.get(p['status'], p['status']), BLUE))]),
            ft.Text(f"{cust.get('full_name') or 'Customer'} · {cust.get('phone') or 'no phone'}", size=12, color=MUTED),
            ft.Text(f"Order #{short_id(p['order_id'])} · narration RJ-{short_id(p['order_id']).upper()}", size=12),
            ft.Text(f"Paid from: {p.get('payer_name') or '-'}"
                    + (f" · Ref: {p['reference']}" if p.get('reference') else ''), size=12),
            ft.Text(fmt_dt(p['created_at']), size=11, color=MUTED),
            ft.Text(f"Note: {p['admin_note']}", size=12, color=MUTED, visible=bool(p.get('admin_note'))),
        ]
        if pending and with_actions:
            body.append(ft.Row([primary_button('Confirm payment', lambda e, x=p: review(x, True)),
                                outline_button('Reject', lambda e, x=p: reject_dialog(x))], wrap=True, spacing=8))
        return card(ft.Column(body, spacing=4))

    @guard
    def load_payments():
        rows = pharmacy.all_payments()
        rows.sort(key=lambda p: (p.get('status') != 'pending'))  # pending first, stable otherwise
        payments_list.controls = [payment_card(p) for p in rows] or \
                                 [empty_state(ft.Icons.PAYMENTS, 'No payments submitted yet.')]
        page.update()

    orders_body = ft.Container(content=tab_view(orders_list), expand=True)

    def show_orders(i):
        orders_body.content = tab_view(orders_list) if i == 0 else tab_view(payments_list)
        page.update()
        (load_orders if i == 0 else load_payments)()

    orders_bar = ChipBar(page, ['Active orders', 'Payments'], show_orders)
    orders_view = ft.Column([orders_bar.control, orders_body], expand=True, spacing=10)

    def load_orders_tab():
        show_orders(orders_bar.index)

    # ------------------------------------------------------------ products
    products_col = ft.Column(spacing=10)
    product_search = ft.TextField(hint_text='Search products', prefix_icon=ft.Icons.SEARCH, expand=True,
                                  border_radius=12, on_change=lambda e: render_products())
    cache = {'products': []}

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
            content=ft.Column([name, desc, price, stock, rx, active, err], tight=True, width=340,
                              scroll=ft.ScrollMode.AUTO),
            actions=[text_button('Cancel', lambda e: close_dialog(page, dlg)), primary_button('Save', save)])
        open_dialog(page, dlg)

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
                ft.Column([ft.Text(p['name'], weight=ft.FontWeight.BOLD),
                           ft.Text(f"{money(p['price'])} · Stock {p.get('stock_quantity', 0)}", size=12, color=MUTED),
                           ft.Row(tags, spacing=6, wrap=True)], expand=True, spacing=3),
                ft.IconButton(ft.Icons.EDIT, icon_color=BLUE, on_click=lambda e, x=p: product_dialog(x)),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER)))
        products_col.controls = rows or [empty_state(ft.Icons.INVENTORY_2, 'No products found.')]
        page.update()

    @guard
    def load_products():
        cache['products'] = pharmacy.admin_products()
        render_products()

    products_view = tab_view(
        ft.Row([product_search, primary_button('Add', lambda e: product_dialog(), icon=ft.Icons.ADD)]),
        products_col)

    # ------------------------------------------------------------ customers
    customers_col = ft.Column(spacing=10)
    customer_search = ft.TextField(hint_text='Search customers', prefix_icon=ft.Icons.SEARCH, border_radius=12,
                                   on_change=lambda e: render_customers())
    ccache = {'rows': []}

    def customer_dialog(c):
        def msg(e):
            close_dialog(page, dlg)
            open_thread(c['id'], c.get('full_name') or 'Customer')

        def note(e):
            close_dialog(page, dlg)
            send_notification_dialog(c['id'], c.get('full_name') or 'Customer')

        dlg = ft.AlertDialog(
            modal=True, title=ft.Text(c.get('full_name') or 'Customer'),
            content=ft.Column([
                ft.Text(f"Phone: {c.get('phone') or '-'}"),
                ft.Text(f"Address: {c.get('address') or '-'}"),
                ft.Text(f"Orders: {c.get('orders', 0)} · Paid: {money(c.get('spent'))}"),
            ], tight=True, width=320),
            actions=[text_button('Close', lambda e: close_dialog(page, dlg)),
                     outline_button('Notify', note), primary_button('Message', msg)])
        open_dialog(page, dlg)

    def render_customers():
        term = (customer_search.value or '').strip().lower()
        rows = []
        for c in ccache['rows']:
            hay = f"{c.get('full_name') or ''} {c.get('phone') or ''}".lower()
            if term and term not in hay:
                continue
            initial = (c.get('full_name') or 'C')[:1].upper()
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Container(ft.Text(initial, color=WHITE, weight=ft.FontWeight.BOLD), bgcolor=BLUE,
                                 width=42, height=42, border_radius=21, alignment=ft.Alignment.CENTER),
                    ft.Column([ft.Text(c.get('full_name') or 'Customer', weight=ft.FontWeight.BOLD),
                               ft.Text(f"{c.get('phone') or 'no phone'} · {c.get('orders', 0)} orders · "
                                       f"{money(c.get('spent'))}", size=12, color=MUTED)], expand=True, spacing=2),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=ft.Colors.BLUE_GREY_300),
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12),
                padding=12, bgcolor=WHITE, border_radius=14, on_click=lambda e, x=c: customer_dialog(x)))
        customers_col.controls = rows or [empty_state(ft.Icons.PEOPLE_OUTLINE, 'No customers found.')]
        page.update()

    @guard
    def load_customers():
        ccache['rows'] = pharmacy.customers()
        render_customers()

    customers_view = tab_view(customer_search, customers_col)

    # ------------------------------------------------------------ notifications (admin -> customers)
    def send_notification_dialog(customer_id=None, name=''):
        title = ft.TextField(label='Title')
        body = ft.TextField(label='Message', multiline=True, min_lines=3)
        err = ft.Text('', color=ft.Colors.RED_700, size=12)

        def send(e):
            try:
                n = pharmacy.send_notification(title.value or '', body.value or '', customer_id)
            except Exception as ex:
                err.value = str(ex)
                page.update()
                return
            close_dialog(page, dlg)
            notify(page, f'Notification sent to {n} customer(s).')

        dlg = ft.AlertDialog(
            modal=True, title=ft.Text(f'Notify {name}' if customer_id else 'Notify all customers'),
            content=ft.Column([title, body, err], tight=True, width=320),
            actions=[text_button('Cancel', lambda e: close_dialog(page, dlg)), primary_button('Send', send)])
        open_dialog(page, dlg)

    # ------------------------------------------------------------ support inbox + thread
    def open_inbox():
        listing = ft.Column(spacing=8)

        @guard
        def load():
            rows = []
            for t in pharmacy.support_threads():
                rows.append(ft.Container(
                    content=ft.Row([
                        ft.Column([ft.Text(t['name'], weight=ft.FontWeight.BOLD),
                                   ft.Text(t['last_body'], size=12, color=MUTED, max_lines=1,
                                           overflow=ft.TextOverflow.ELLIPSIS),
                                   ft.Text(fmt_dt(t['last_at']), size=10, color=MUTED)], expand=True, spacing=2),
                        pill(f"{t['unread']} new", ft.Colors.RED_700) if t['unread'] else ft.Container(),
                    ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    padding=12, bgcolor=WHITE, border_radius=14,
                    on_click=lambda e, x=t: open_thread(x['customer_id'], x['name'])))
            listing.controls = rows or [empty_state(ft.Icons.SUPPORT_AGENT, 'No support conversations yet.')]
            page.update()
            load_counts()

        shell().open_page('Support inbox', tab_view(
            ft.Row([ft.Text('Customer conversations', color=MUTED, expand=True),
                    ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: load())]),
            listing), load)

    def open_thread(customer_id, name):
        chat = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True, auto_scroll=True)
        box = ft.TextField(hint_text='Type your reply…', expand=True, border_radius=20, on_submit=lambda e: send())

        @guard
        def load():
            msgs = pharmacy.support_messages(customer_id)
            chat.controls = [bubble(m['body'], m['sender_role'] == 'admin', fmt_dt(m['created_at'])) for m in msgs] or \
                            [empty_state(ft.Icons.CHAT_BUBBLE_OUTLINE, 'No messages yet.')]
            page.update()
            if any(m['sender_role'] == 'customer' and not m.get('is_read') for m in msgs):
                pharmacy.mark_thread_read_admin(customer_id)
                load_counts()

        def send():
            try:
                pharmacy.admin_reply(uid, customer_id, box.value or '')
                box.value = ''
                load()
            except Exception as ex:
                notify(page, ex, True)

        shell().open_page(name, ft.Column([
            ft.Row([text_button('← All conversations', lambda e: open_inbox()),
                    ft.IconButton(ft.Icons.REFRESH, on_click=lambda e: load())],
                   alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            chat,
            ft.Row([box, ft.IconButton(ft.Icons.SEND, icon_color=BLUE, on_click=lambda e: send())]),
        ], expand=True, spacing=6), load)

    # ------------------------------------------------------------ history
    def open_history():
        listing = ft.Column(spacing=10)

        @guard
        def load():
            if bar.index == 0:
                rows = [order_card(o) for o in pharmacy.all_orders(limit=200) if o.get('status') in CLOSED]
                empty = 'No completed or cancelled orders yet.'
            else:
                rows = [payment_card(p, False) for p in pharmacy.all_payments(limit=200)
                        if p.get('status') != 'pending']
                empty = 'No reviewed payments yet.'
            listing.controls = rows or [empty_state(ft.Icons.HISTORY, empty)]
            page.update()

        bar = ChipBar(page, ['Closed orders', 'Payments'], lambda i: load())
        shell().open_page('History', ft.Column([bar.control, tab_view(listing)], expand=True, spacing=10), load)

    # ------------------------------------------------------------ profile
    def open_profile():
        name = ft.TextField(label='Full name', value=user.get('full_name') or '', border_radius=12)
        phone = ft.TextField(label='Phone', value=user.get('phone') or '', border_radius=12)
        new_pw = ft.TextField(label='New password (min 8 characters)', password=True, can_reveal_password=True,
                              border_radius=12)

        def save(e):
            try:
                row = pharmacy.update_profile(uid, name.value or '', phone.value or '', user.get('address') or '')
                user.update(row)
                notify(page, 'Profile updated.')
            except Exception as ex:
                notify(page, ex, True)

        def change_pw(e):
            try:
                if not auth:
                    raise ValueError('Password change is unavailable.')
                auth.update_password(new_pw.value or '')
                new_pw.value = ''
                notify(page, 'Password changed.')
                page.update()
            except Exception as ex:
                notify(page, ex, True)

        shell().open_page('Admin profile', tab_view(
            card(ft.Row([
                ft.Container(ft.Text((user.get('full_name') or 'A')[:1].upper(), size=26, weight=ft.FontWeight.BOLD,
                                     color=WHITE), bgcolor=NAVY, width=60, height=60, border_radius=30,
                             alignment=ft.Alignment.CENTER),
                ft.Column([ft.Text(user.get('full_name') or 'Admin', size=18, weight=ft.FontWeight.BOLD),
                           ft.Text(getattr(auth, 'email', '') or '', size=12, color=MUTED),
                           pill('Admin', NAVY)], spacing=3, expand=True)], spacing=14)),
            name, phone, primary_button('Save changes', save),
            heading('Security', 16), new_pw, outline_button('Change password', change_pw),
            ft.Divider(),
            outline_button('Sign out', lambda e: logout(), icon=ft.Icons.LOGOUT),
        ))

    # ------------------------------------------------------------ more
    more_view = tab_view(
        heading('More'),
        menu_tile(ft.Icons.SUPPORT_AGENT, 'Support inbox', 'Read and reply to customer messages', lambda e: open_inbox()),
        menu_tile(ft.Icons.CAMPAIGN, 'Send notification', 'Broadcast an announcement to all customers',
                  lambda e: send_notification_dialog()),
        menu_tile(ft.Icons.HISTORY, 'History', 'Closed orders and reviewed payments', lambda e: open_history()),
        menu_tile(ft.Icons.PERSON, 'My profile', 'Your account and password', lambda e: open_profile()),
        ft.Divider(),
        outline_button('Sign out', lambda e: logout(), icon=ft.Icons.LOGOUT),
    )

    # ------------------------------------------------------------ assemble
    tabs = [
        {'label': 'Dashboard', 'icon': ft.Icons.DASHBOARD, 'view': dash, 'load': load_dashboard},
        {'label': 'Orders', 'icon': ft.Icons.RECEIPT_LONG, 'view': orders_view, 'load': load_orders_tab},
        {'label': 'Products', 'icon': ft.Icons.INVENTORY_2, 'view': products_view, 'load': load_products},
        {'label': 'Customers', 'icon': ft.Icons.PEOPLE, 'view': customers_view, 'load': load_customers},
        {'label': 'More', 'icon': ft.Icons.MENU, 'view': more_view},
    ]
    actions = [
        {'key': 'support', 'icon': ft.Icons.SUPPORT_AGENT, 'tooltip': 'Support inbox', 'on_click': lambda e: open_inbox()},
        {'key': 'send', 'icon': ft.Icons.CAMPAIGN, 'tooltip': 'Send notification',
         'on_click': lambda e: send_notification_dialog()},
    ]
    S['shell'] = build_shell(page, 'Pharmacy admin', tabs, logout, actions=actions, after_nav=load_counts)
    S['shell'].select(0)
