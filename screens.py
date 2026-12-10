import flet as ft

NAVY = '#102A43'
BLUE = '#1769AA'


def notify(page, message, error=False):
    page.snack_bar = ft.SnackBar(content=ft.Text(str(message)), bgcolor=ft.Colors.RED_700 if error else ft.Colors.GREEN_700)
    page.snack_bar.open = True
    page.update()


def app_shell(page, title, content, logout):
    page.controls.clear()
    page.appbar = ft.AppBar(
        title=ft.Text(title, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
        bgcolor=NAVY,
        actions=[ft.IconButton(ft.Icons.LOGOUT, tooltip='Sign out', icon_color=ft.Colors.WHITE, on_click=lambda e: logout())],
    )
    page.add(ft.Container(content=content, padding=18, expand=True))
    page.update()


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
        action.text = 'Create account' if state['signup'] else 'Sign in'
        switch.text = 'Already registered? Sign in' if state['signup'] else 'New customer? Create an account'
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

    action = ft.ElevatedButton('Sign in', on_click=submit, width=300)
    switch = ft.TextButton('New customer? Create an account', on_click=toggle)
    card = ft.Container(
        width=420, padding=28, border_radius=18, bgcolor=ft.Colors.WHITE,
        content=ft.Column([
            ft.Icon(ft.Icons.LOCAL_PHARMACY, size=54, color=BLUE),
            ft.Text('RescueJah Pharmacy', size=26, weight=ft.FontWeight.BOLD, color=NAVY),
            status, full_name, phone, email, password, action, switch,
            ft.Text('Your account is separate from RescueJah Savings.', size=11, color=ft.Colors.BLUE_GREY_500),
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=14),
    )
    page.controls.clear(); page.appbar = None
    page.add(ft.Container(content=card, alignment=ft.Alignment.CENTER, expand=True, padding=20))
    page.update()


def customer_home(page, user, pharmacy, ai, logout):
    search = ft.TextField(label='Search medicines and health products', prefix_icon=ft.Icons.SEARCH)
    products_view = ft.Column(spacing=8)
    cart = {}
    cart_view = ft.Column()
    address = ft.TextField(label='Delivery address', multiline=True, min_lines=2)
    notes = ft.TextField(label='Order notes (optional)', multiline=True)
    orders_view = ft.Column()
    diagnostics_view = ft.Column()
    question = ft.TextField(label='Ask a general health information question', multiline=True, min_lines=2)
    answer = ft.Text()
    prescription_path = ft.TextField(label='Prescription file path (upload feature available in desktop/local mode)')

    def refresh_cart():
        cart_view.controls = [ft.Text(f"{k[:8]} · Quantity: {v}") for k, v in cart.items()] or [ft.Text('Your cart is empty.')]
        page.update()

    def add_product(p):
        cart[p['id']] = cart.get(p['id'], 0) + 1
        refresh_cart()
        notify(page, f"Added {p['name']} to cart.")

    def load_products(e=None):
        try:
            products_view.controls.clear()
            for p in pharmacy.products(search.value or ''):
                stock = int(p.get('stock_quantity') or 0)
                products_view.controls.append(ft.Card(content=ft.Container(padding=12, content=ft.Row([
                    ft.Column([
                        ft.Text(p['name'], weight=ft.FontWeight.BOLD),
                        ft.Text(p.get('description') or 'No description'),
                        ft.Text(f"₦{float(p['price']):,.2f} · Available: {stock}"),
                        ft.Text('Prescription required' if p.get('requires_prescription') else 'General sale item', size=11),
                    ], expand=True, spacing=4),
                    ft.IconButton(ft.Icons.ADD_SHOPPING_CART, disabled=stock < 1,
                                  on_click=lambda e, item=p: add_product(item)),
                ]))))
            if not products_view.controls:
                products_view.controls.append(ft.Text('No active products found.'))
            page.update()
        except Exception as ex: notify(page, ex, True)

    def checkout(e):
        try:
            items = [{'product_id': k, 'quantity': v} for k, v in cart.items()]
            order = pharmacy.create_order(items, address.value or '', notes.value or '')
            cart.clear(); refresh_cart()
            notify(page, f"Order created: {str(order.get('id', ''))[:8]}. Payment is currently unpaid.")
            load_orders()
        except Exception as ex: notify(page, ex, True)

    def load_orders(e=None):
        try:
            orders_view.controls.clear()
            for o in pharmacy.customer_orders(user['id']):
                orders_view.controls.append(ft.Card(content=ft.Container(padding=10, content=ft.Column([
                    ft.Text(f"Order {str(o['id'])[:8]} · ₦{float(o['total_amount']):,.2f}", weight=ft.FontWeight.BOLD),
                    ft.Text(f"Status: {o['status']} | Payment: {o['payment_status']}"),
                    ft.Text(o.get('delivery_address') or ''),
                ]))))
            if not orders_view.controls: orders_view.controls.append(ft.Text('No orders yet.'))
            page.update()
        except Exception as ex: notify(page, ex, True)

    def load_diagnostics(e=None):
        try:
            diagnostics_view.controls.clear()
            for s in pharmacy.diagnostic_services():
                diagnostics_view.controls.append(ft.ListTile(
                    title=ft.Text(s['name']),
                    subtitle=ft.Text(f"{s.get('description') or ''} · ₦{float(s['price']):,.2f}"),
                ))
            if not diagnostics_view.controls: diagnostics_view.controls.append(ft.Text('No diagnostic services listed yet.'))
            page.update()
        except Exception as ex: notify(page, ex, True)

    def ask(e):
        try:
            answer.value = ai.ask(question.value or '')
            page.update()
        except Exception as ex: notify(page, ex, True)

    def upload(e):
        try:
            path = (prescription_path.value or '').strip()
            if not path: raise ValueError('Enter a file path available to the running app.')
            import os
            if not os.path.isfile(path): raise ValueError('That file path is not accessible to the app server.')
            name = os.path.basename(path)
            pharmacy.upload_prescription(user['id'], path, name)
            notify(page, 'Prescription uploaded securely for pharmacist review.')
        except Exception as ex: notify(page, ex, True)

    body = ft.Column([
        ft.Text(f"Welcome, {user.get('full_name') or 'Customer'}", size=23, weight=ft.FontWeight.BOLD),
        ft.Text('Browse catalogue', size=18, weight=ft.FontWeight.BOLD), search,
        ft.ElevatedButton('Search products', on_click=load_products), products_view,
        ft.Divider(), ft.Text('Shopping cart', size=18, weight=ft.FontWeight.BOLD), cart_view,
        address, notes, ft.ElevatedButton('Place order', on_click=checkout),
        ft.Divider(), ft.Text('My orders', size=18, weight=ft.FontWeight.BOLD),
        ft.OutlinedButton('Refresh orders', on_click=load_orders), orders_view,
        ft.Divider(), ft.Text('Prescription submission', size=18, weight=ft.FontWeight.BOLD),
        ft.Text('Accepted formats: PDF, JPG and PNG. Maximum 8 MB. Use a secure customer device.'),
        prescription_path, ft.OutlinedButton('Upload prescription', on_click=upload),
        ft.Divider(), ft.Text('Diagnostic services', size=18, weight=ft.FontWeight.BOLD),
        ft.OutlinedButton('Load available services', on_click=load_diagnostics), diagnostics_view,
        ft.Divider(), ft.Text('General health information', size=18, weight=ft.FontWeight.BOLD),
        question, ft.ElevatedButton('Ask information assistant', on_click=ask), answer,
        ft.Text('This assistant does not diagnose conditions or prescribe medicines. Consult a licensed pharmacist or clinician.', size=11, color=ft.Colors.BLUE_GREY_600),
    ], spacing=12, scroll=ft.ScrollMode.AUTO)
    refresh_cart(); app_shell(page, 'RescueJah Pharmacy', body, logout); load_products()


def pharmacist_dashboard(page, user, pharmacy, logout):
    queue = ft.Column()
    def refresh(e=None):
        try:
            queue.controls.clear()
            for item in pharmacy.pharmacist_queue():
                customer = item.get('pharmacy_profiles') or {}
                path = item.get('private_object_path') or ''
                def review(record, status):
                    try:
                        pharmacy.review_prescription(record['id'], user['id'], status)
                        notify(page, 'Prescription review recorded.')
                        refresh()
                    except Exception as ex: notify(page, ex, True)
                queue.controls.append(ft.Card(content=ft.Container(padding=12, content=ft.Column([
                    ft.Text(f"Prescription {str(item['id'])[:8]}", weight=ft.FontWeight.BOLD),
                    ft.Text(f"Customer: {customer.get('full_name') or 'Customer'} · {customer.get('phone') or ''}"),
                    ft.Text('Private document stored. Open it only for authorized clinical review.'),
                    ft.Text(f"Storage object: {path}"),
                    ft.Row([
                        ft.ElevatedButton('Approve', on_click=lambda e, x=item: review(x, 'approved')),
                        ft.OutlinedButton('Reject', on_click=lambda e, x=item: review(x, 'rejected')),
                    ]),
                ]))))
            if not queue.controls: queue.controls.append(ft.Text('No pending prescriptions.'))
            page.update()
        except Exception as ex: notify(page, ex, True)
    app_shell(page, 'Pharmacist workspace', ft.Column([
        ft.Text('Prescription review queue', size=22, weight=ft.FontWeight.BOLD),
        ft.Text('Only verified, appropriately licensed pharmacists should approve or reject prescriptions.'),
        ft.ElevatedButton('Refresh queue', on_click=refresh), queue,
    ], spacing=12, scroll=ft.ScrollMode.AUTO), logout)
    refresh()


def admin_dashboard(page, user, pharmacy, logout):
    summary = ft.Column()
    products = ft.Column()
    def refresh(e=None):
        try:
            d = pharmacy.admin_summary()
            summary.controls = [
                ft.ListTile(title=ft.Text('Total orders'), trailing=ft.Text(str(d['orders']))),
                ft.ListTile(title=ft.Text('Pending orders'), trailing=ft.Text(str(d['pending']))),
                ft.ListTile(title=ft.Text('Paid order value'), trailing=ft.Text(f"₦{d['revenue']:,.2f}")),
                ft.ListTile(title=ft.Text('Low-stock products'), trailing=ft.Text(str(d['low_stock']))),
            ]
            products.controls.clear()
            for p in pharmacy.admin_products():
                products.controls.append(ft.ListTile(
                    title=ft.Text(p['name']),
                    subtitle=ft.Text(f"₦{float(p['price']):,.2f} · Stock {p['stock_quantity']} · {'Active' if p['is_active'] else 'Inactive'}"),
                ))
            page.update()
        except Exception as ex: notify(page, ex, True)
    app_shell(page, 'Pharmacy administration', ft.Column([
        ft.Text('Business overview', size=22, weight=ft.FontWeight.BOLD),
        ft.ElevatedButton('Refresh dashboard', on_click=refresh), summary,
        ft.Divider(), ft.Text('Product catalogue', size=18, weight=ft.FontWeight.BOLD), products,
        ft.Text('This dashboard is read-only for catalogue records in this release. Use Supabase dashboard with an authorized admin account for catalogue maintenance.'),
    ], spacing=12, scroll=ft.ScrollMode.AUTO), logout)
    refresh()
