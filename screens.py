import flet as ft

def shell(page, title, body, on_logout=None):
    page.controls.clear()
    page.appbar = ft.AppBar(
        title=ft.Text(title, weight=ft.FontWeight.BOLD),
        bgcolor=ft.Colors.BLUE_900,
        color=ft.Colors.WHITE,
        actions=[ft.IconButton(ft.Icons.LOGOUT, tooltip="Sign out", on_click=lambda e: on_logout())] if on_logout else [],
    )
    page.add(ft.Container(content=body, padding=18, expand=True))
    page.update()

def login_screen(page, auth, notify, on_success):
    email = ft.TextField(label="Email", keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(label="Password", password=True, can_reveal_password=True)
    name = ft.TextField(label="Full name")
    phone = ft.TextField(label="Phone number")
    signup_mode = {"value": False}

    def submit(e):
        try:
            if signup_mode["value"]:
                auth.sign_up(email.value.strip(), password.value, name.value.strip(), phone.value.strip())
                notify("Account created. Check your email if confirmation is required.")
            else:
                auth.sign_in(email.value.strip(), password.value)
                profile = auth.current_profile()
                if not profile:
                    raise ValueError("Your profile is not ready. Contact support.")
                on_success(profile)
        except Exception as ex:
            notify(str(ex), True)

    def toggle(e):
        signup_mode["value"] = not signup_mode["value"]
        name.visible = signup_mode["value"]
        phone.visible = signup_mode["value"]
        action.text = "Create account" if signup_mode["value"] else "Sign in"
        switch.text = "Already registered? Sign in" if signup_mode["value"] else "New customer? Create an account"
        page.update()

    action = ft.ElevatedButton("Sign in", on_click=submit, width=300)
    switch = ft.TextButton("New customer? Create an account", on_click=toggle)
    name.visible = False
    phone.visible = False
    card = ft.Container(
        content=ft.Column([
            ft.Icon(ft.Icons.LOCAL_PHARMACY, size=54, color=ft.Colors.BLUE_800),
            ft.Text("RescueJah Pharmacy", size=25, weight=ft.FontWeight.BOLD),
            ft.Text("Medicines, diagnostics and trusted pharmacy care"),
            name, phone, email, password, action, switch,
        ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=14),
        width=380, padding=28, border_radius=18, bgcolor=ft.Colors.WHITE,
        shadow=ft.BoxShadow(blur_radius=18, color=ft.Colors.BLACK12),
    )
    page.controls.clear()
    page.appbar = None
    page.add(ft.Container(content=card, alignment=ft.Alignment.CENTER, expand=True, padding=20))
    page.update()

def customer_home(page, user, pharmacy, ai, notify, logout):
    search = ft.TextField(label="Search medicines", prefix_icon=ft.Icons.SEARCH, on_submit=lambda e: load_products())
    products_col = ft.Column(spacing=8)
    cart = []
    address = ft.TextField(label="Delivery address", multiline=True)
    orders_col = ft.Column()
    assistant_question = ft.TextField(label="Ask a general health question", multiline=True)
    assistant_answer = ft.Text()
    def load_products():
        try:
            products_col.controls.clear()
            for p in pharmacy.products(search.value or ""):
                products_col.controls.append(ft.Card(content=ft.Container(padding=12, content=ft.Row([
                    ft.Column([ft.Text(p["name"], weight=ft.FontWeight.BOLD), ft.Text(p.get("description") or ""), ft.Text(f"₦{float(p['price']):,.2f} · Stock: {p['stock_quantity']}")], expand=True),
                    ft.IconButton(ft.Icons.ADD_SHOPPING_CART, on_click=lambda e, item=p: add_to_cart(item))
                ]))))
            page.update()
        except Exception as ex:
            notify(str(ex), True)
    def add_to_cart(p):
        existing = next((x for x in cart if x["product_id"] == p["id"]), None)
        if existing: existing["quantity"] += 1
        else: cart.append({"product_id": p["id"], "quantity": 1})
        notify(f"Added {p['name']} to cart")
    def checkout(e):
        try:
            order = pharmacy.create_order(user["id"], cart, address.value or "")
            cart.clear()
            notify(f"Order {order['id']} created. Payment is not yet collected.")
        except Exception as ex:
            notify(str(ex), True)
    def load_orders(e):
        try:
            orders_col.controls.clear()
            for o in pharmacy.customer_orders(user["id"]):
                orders_col.controls.append(ft.ListTile(title=ft.Text(f"Order #{str(o['id'])[:8]}"), subtitle=ft.Text(f"{o['status']} · {o['payment_status']} · ₦{o['total_amount']}")))
            page.update()
        except Exception as ex: notify(str(ex), True)
    def ask_ai(e):
        assistant_answer.value = ai.ask(assistant_question.value or "")
        page.update()
    body = ft.Column([
        ft.Text(f"Welcome, {user.get('full_name') or 'Customer'}", size=22, weight=ft.FontWeight.BOLD),
        ft.Text("Shop medicines", size=18, weight=ft.FontWeight.BOLD),
        search, ft.ElevatedButton("Search", on_click=lambda e: load_products()), products_col,
        ft.Divider(), ft.Text("Checkout", size=18, weight=ft.FontWeight.BOLD),
        address, ft.ElevatedButton("Create order", on_click=checkout),
        ft.Divider(), ft.Text("My orders", size=18, weight=ft.FontWeight.BOLD),
        ft.ElevatedButton("Refresh orders", on_click=load_orders), orders_col,
        ft.Divider(), ft.Text("AI health information", size=18, weight=ft.FontWeight.BOLD),
        assistant_question, ft.ElevatedButton("Ask assistant", on_click=ask_ai), assistant_answer,
    ], scroll=ft.ScrollMode.AUTO, spacing=12)
    shell(page, "RescueJah Pharmacy", body, logout)
    load_products()

def pharmacist_dashboard(page, user, pharmacy, notify, logout):
    queue = ft.Column()
    def refresh(e=None):
        try:
            queue.controls.clear()
            for item in pharmacy.pharmacist_queue():
                queue.controls.append(ft.Card(content=ft.Container(padding=12, content=ft.Column([
                    ft.Text(f"Prescription #{str(item['id'])[:8]}", weight=ft.FontWeight.BOLD),
                    ft.Text(f"Customer: {(item.get('profiles') or {}).get('full_name', 'Customer')}"),
                    ft.Text("Review the original prescription securely before making a decision."),
                    ft.Row([
                        ft.ElevatedButton("Approve", on_click=lambda e, x=item: review(x, "approved")),
                        ft.OutlinedButton("Reject", on_click=lambda e, x=item: review(x, "rejected")),
                    ])
                ]))))
            page.update()
        except Exception as ex: notify(str(ex), True)
    def review(item, status):
        try:
            pharmacy.review_prescription(item["id"], user["id"], status)
            notify("Prescription review saved")
            refresh()
        except Exception as ex: notify(str(ex), True)
    shell(page, "Pharmacist workspace", ft.Column([
        ft.Text("Prescription review queue", size=22, weight=ft.FontWeight.BOLD),
        ft.Text("Only a registered, authorized pharmacist should review prescriptions."),
        ft.ElevatedButton("Refresh queue", on_click=refresh), queue
    ], spacing=12), logout)
    refresh()

def admin_dashboard(page, user, pharmacy, notify, logout):
    summary = ft.Column()
    def refresh(e=None):
        try:
            data = pharmacy.admin_summary()
            summary.controls = [
                ft.ListTile(title=ft.Text("Total orders"), trailing=ft.Text(str(data["orders"]))),
                ft.ListTile(title=ft.Text("Pending orders"), trailing=ft.Text(str(data["pending"]))),
                ft.ListTile(title=ft.Text("Paid order value"), trailing=ft.Text(f"₦{data['revenue']:,.2f}")),
                ft.ListTile(title=ft.Text("Low-stock products"), trailing=ft.Text(str(data["low_stock"]))),
            ]
            page.update()
        except Exception as ex: notify(str(ex), True)
    shell(page, "Administration", ft.Column([
        ft.Text("Business overview", size=22, weight=ft.FontWeight.BOLD),
        ft.ElevatedButton("Refresh overview", on_click=refresh), summary,
        ft.Text("Product, staff, finance and compliance management modules are staged for the next implementation phase.")
    ], spacing=12), logout)
    refresh()
