
import os
import flet as ft

NAVY = "#102A43"
BLUE = "#1769AA"


# =====================================================
# NOTIFICATIONS
# =====================================================

def notify(page, message, error=False):
    page.snack_bar = ft.SnackBar(
        content=ft.Text(str(message)),
        bgcolor=(
            ft.Colors.RED_700
            if error
            else ft.Colors.GREEN_700
        ),
    )
    page.snack_bar.open = True
    page.update()


# =====================================================
# APPLICATION SHELL
# =====================================================

def app_shell(page, title, content, logout):
    page.controls.clear()

    page.appbar = ft.AppBar(
        title=ft.Text(
            title,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.WHITE,
        ),
        bgcolor=NAVY,
        actions=[
            ft.IconButton(
                icon=ft.Icons.LOGOUT,
                tooltip="Sign out",
                icon_color=ft.Colors.WHITE,
                on_click=lambda e: logout(),
            )
        ],
    )

    page.add(
        ft.Container(
            content=content,
            padding=18,
            expand=True,
        )
    )

    page.update()


# =====================================================
# LOGIN AND REGISTRATION
# =====================================================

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

    def toggle(e):
        state["signup"] = not state["signup"]

        full_name.visible = state["signup"]
        phone.visible = state["signup"]

        action.content = (
            "Create account"
            if state["signup"]
            else "Sign in"
        )

        switch.text = (
            "Already registered? Sign in"
            if state["signup"]
            else "New customer? Create an account"
        )

        status.value = (
            "Create your customer account."
            if state["signup"]
            else "Sign in to your account."
        )

        page.update()

    def submit(e):
        try:
            if state["signup"]:

                if not email.value or not password.value:
                    raise ValueError(
                        "Enter your email and password."
                    )

                auth.sign_up(
                    email.value.strip(),
                    password.value,
                    full_name.value or "",
                    phone.value or "",
                )

                notify(
                    page,
                    "Account created. Check your email if confirmation is enabled, then sign in.",
                )

                toggle(None)

            else:

                if not email.value or not password.value:
                    raise ValueError(
                        "Enter your email and password."
                    )

                auth.sign_in(
                    email.value.strip(),
                    password.value,
                )

                profile = auth.current_profile()

                if not profile:
                    raise ValueError(
                        "Your pharmacy profile is still being created. Wait briefly and sign in again."
                    )

                on_login(profile)

        except Exception as ex:
            notify(page, str(ex), True)

    action = ft.Button(
        content="Sign in",
        on_click=submit,
        width=300,
    )

    switch = ft.TextButton(
        text="New customer? Create an account",
        on_click=toggle,
    )

    card = ft.Container(
        width=420,
        padding=28,
        border_radius=18,
        bgcolor=ft.Colors.WHITE,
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
        ),
    )

    page.controls.clear()
    page.appbar = None

    page.add(
        ft.Container(
            content=card,
            alignment=ft.Alignment.CENTER,
            expand=True,
            padding=20,
        )
    )

    page.update()


# =====================================================
# CUSTOMER DASHBOARD
# =====================================================

def customer_home(page, user, pharmacy, ai, logout):

    search = ft.TextField(
        label="Search medicines and health products",
        prefix_icon=ft.Icons.SEARCH,
    )

    products_view = ft.Column(spacing=8)

    cart = {}

    cart_view = ft.Column()

    address = ft.TextField(
        label="Delivery address",
        multiline=True,
        min_lines=2,
    )

    notes = ft.TextField(
        label="Order notes (optional)",
        multiline=True,
    )

    orders_view = ft.Column()

    diagnostics_view = ft.Column()

    question = ft.TextField(
        label="Ask a general health information question",
        multiline=True,
        min_lines=2,
    )

    answer = ft.Text()

    prescription_path = ft.TextField(
        label="Prescription file path (desktop/local mode only)"
    )

    # -----------------------------------------------
    # CART
    # -----------------------------------------------

    def refresh_cart():

        cart_view.controls = [
            ft.Text(
                f"{product_id[:8]} · Quantity: {quantity}"
            )
            for product_id, quantity in cart.items()
        ] or [
            ft.Text("Your cart is empty.")
        ]

        page.update()

    def add_product(product):

        product_id = product["id"]

        cart[product_id] = (
            cart.get(product_id, 0) + 1
        )

        refresh_cart()

        notify(
            page,
            f"Added {product['name']} to cart.",
        )

    # -----------------------------------------------
    # PRODUCTS
    # -----------------------------------------------

    def load_products(e=None):

        try:
            products_view.controls.clear()

            products = pharmacy.products(
                search.value or ""
            )

            for product in products:

                stock = int(
                    product.get("stock_quantity") or 0
                )

                product_card = ft.Card(
                    content=ft.Container(
                        padding=12,
                        content=ft.Row(
                            [
                                ft.Column(
                                    [
                                        ft.Text(
                                            product["name"],
                                            weight=ft.FontWeight.BOLD,
                                        ),

                                        ft.Text(
                                            product.get("description")
                                            or "No description"
                                        ),

                                        ft.Text(
                                            f"₦{float(product['price']):,.2f} · Available: {stock}"
                                        ),

                                        ft.Text(
                                            (
                                                "Prescription required"
                                                if product.get("requires_prescription")
                                                else "General sale item"
                                            ),
                                            size=11,
                                        ),
                                    ],
                                    expand=True,
                                    spacing=4,
                                ),

                                ft.IconButton(
                                    icon=ft.Icons.ADD_SHOPPING_CART,
                                    disabled=stock < 1,
                                    on_click=lambda e, item=product: add_product(item),
                                ),
                            ]
                        ),
                    )
                )

                products_view.controls.append(
                    product_card
                )

            if not products_view.controls:
                products_view.controls.append(
                    ft.Text("No active products found.")
                )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # CHECKOUT
    # -----------------------------------------------

    def checkout(e):

        try:

            if not cart:
                raise ValueError(
                    "Your shopping cart is empty."
                )

            if not address.value or len(address.value.strip()) < 5:
                raise ValueError(
                    "Enter a valid delivery address."
                )

            items = [
                {
                    "product_id": product_id,
                    "quantity": quantity,
                }
                for product_id, quantity in cart.items()
            ]

            order = pharmacy.create_order(
                items,
                address.value.strip(),
                notes.value or "",
            )

            cart.clear()

            refresh_cart()

            notify(
                page,
                f"Order created: {str(order.get('id', ''))[:8]}. Payment is currently unpaid.",
            )

            load_orders()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # CUSTOMER ORDERS
    # -----------------------------------------------

    def load_orders(e=None):

        try:

            orders_view.controls.clear()

            orders = pharmacy.customer_orders(
                user["id"]
            )

            for order in orders:

                order_card = ft.Card(
                    content=ft.Container(
                        padding=10,
                        content=ft.Column(
                            [
                                ft.Text(
                                    f"Order {str(order['id'])[:8]} · ₦{float(order['total_amount']):,.2f}",
                                    weight=ft.FontWeight.BOLD,
                                ),

                                ft.Text(
                                    f"Status: {order['status']} | Payment: {order['payment_status']}"
                                ),

                                ft.Text(
                                    order.get("delivery_address") or ""
                                ),
                            ]
                        ),
                    )
                )

                orders_view.controls.append(
                    order_card
                )

            if not orders_view.controls:
                orders_view.controls.append(
                    ft.Text("No orders yet.")
                )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # DIAGNOSTIC SERVICES
    # -----------------------------------------------

    def load_diagnostics(e=None):

        try:

            diagnostics_view.controls.clear()

            services = pharmacy.diagnostic_services()

            for service in services:

                diagnostics_view.controls.append(
                    ft.ListTile(
                        title=ft.Text(service["name"]),
                        subtitle=ft.Text(
                            f"{service.get('description') or ''} · ₦{float(service['price']):,.2f}"
                        ),
                    )
                )

            if not diagnostics_view.controls:
                diagnostics_view.controls.append(
                    ft.Text(
                        "No diagnostic services listed yet."
                    )
                )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # GENERAL HEALTH INFORMATION
    # -----------------------------------------------

    def ask(e):

        try:

            if not question.value or not question.value.strip():
                raise ValueError(
                    "Enter a question first."
                )

            answer.value = ai.ask(
                question.value.strip()
            )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # PRESCRIPTION UPLOAD
    # -----------------------------------------------

    def upload(e):

        try:

            path = (
                prescription_path.value or ""
            ).strip()

            if not path:
                raise ValueError(
                    "Enter a file path available to the app server."
                )

            if not os.path.isfile(path):
                raise ValueError(
                    "That file path is not accessible to the app server."
                )

            name = os.path.basename(path)

            pharmacy.upload_prescription(
                user["id"],
                path,
                name,
            )

            notify(
                page,
                "Prescription uploaded securely for pharmacist review.",
            )

            prescription_path.value = ""
            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    # -----------------------------------------------
    # CUSTOMER INTERFACE
    # -----------------------------------------------

    body = ft.Column(
        [
            ft.Text(
                f"Welcome, {user.get('full_name') or 'Customer'}",
                size=23,
                weight=ft.FontWeight.BOLD,
            ),

            ft.Text(
                "Browse catalogue",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            search,

            ft.Button(
                content="Search products",
                on_click=load_products,
            ),

            products_view,

            ft.Divider(),

            ft.Text(
                "Shopping cart",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            cart_view,
            address,
            notes,

            ft.Button(
                content="Place order",
                on_click=checkout,
            ),

            ft.Divider(),

            ft.Text(
                "My orders",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            ft.OutlinedButton(
                content="Refresh orders",
                on_click=load_orders,
            ),

            orders_view,

            ft.Divider(),

            ft.Text(
                "Prescription submission",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            ft.Text(
                "Accepted formats: PDF, JPG and PNG. Maximum 8 MB. Use a secure customer device."
            ),

            prescription_path,

            ft.OutlinedButton(
                content="Upload prescription",
                on_click=upload,
            ),

            ft.Divider(),

            ft.Text(
                "Diagnostic services",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            ft.OutlinedButton(
                content="Load available services",
                on_click=load_diagnostics,
            ),

            diagnostics_view,

            ft.Divider(),

            ft.Text(
                "General health information",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            question,

            ft.Button(
                content="Ask information assistant",
                on_click=ask,
            ),

            answer,

            ft.Text(
                "This assistant does not diagnose conditions or prescribe medicines. Consult a licensed pharmacist or clinician.",
                size=11,
                color=ft.Colors.BLUE_GREY_600,
            ),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )

    refresh_cart()

    app_shell(
        page,
        "RescueJah Pharmacy",
        body,
        logout,
    )

    load_products()


# =====================================================
# PHARMACIST DASHBOARD
# =====================================================

def pharmacist_dashboard(page, user, pharmacy, logout):

    queue = ft.Column()

    def refresh(e=None):

        try:

            queue.controls.clear()

            records = pharmacy.pharmacist_queue()

            for item in records:

                customer = (
                    item.get("pharmacy_profiles") or {}
                )

                path = (
                    item.get("private_object_path") or ""
                )

                def review(record, status):

                    try:

                        pharmacy.review_prescription(
                            record["id"],
                            user["id"],
                            status,
                        )

                        notify(
                            page,
                            "Prescription review recorded.",
                        )

                        refresh()

                    except Exception as ex:
                        notify(page, str(ex), True)

                queue.controls.append(
                    ft.Card(
                        content=ft.Container(
                            padding=12,
                            content=ft.Column(
                                [
                                    ft.Text(
                                        f"Prescription {str(item['id'])[:8]}",
                                        weight=ft.FontWeight.BOLD,
                                    ),

                                    ft.Text(
                                        f"Customer: {customer.get('full_name') or 'Customer'} · {customer.get('phone') or ''}"
                                    ),

                                    ft.Text(
                                        "Private document stored. Open it only for authorized clinical review."
                                    ),

                                    ft.Text(
                                        f"Storage object: {path}"
                                    ),

                                    ft.Row(
                                        [
                                            ft.Button(
                                                content="Approve",
                                                on_click=lambda e, x=item: review(x, "approved"),
                                            ),

                                            ft.OutlinedButton(
                                                content="Reject",
                                                on_click=lambda e, x=item: review(x, "rejected"),
                                            ),
                                        ]
                                    ),
                                ]
                            ),
                        )
                    )
                )

            if not queue.controls:
                queue.controls.append(
                    ft.Text("No pending prescriptions.")
                )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    body = ft.Column(
        [
            ft.Text(
                "Prescription review queue",
                size=22,
                weight=ft.FontWeight.BOLD,
            ),

            ft.Text(
                "Only verified, appropriately licensed pharmacists should approve or reject prescriptions."
            ),

            ft.Button(
                content="Refresh queue",
                on_click=refresh,
            ),

            queue,
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )

    app_shell(
        page,
        "Pharmacist workspace",
        body,
        logout,
    )

    refresh()


# =====================================================
# ADMIN DASHBOARD
# =====================================================

def admin_dashboard(page, user, pharmacy, logout):

    summary = ft.Column()

    products = ft.Column()

    def refresh(e=None):

        try:

            data = pharmacy.admin_summary()

            summary.controls = [
                ft.ListTile(
                    title=ft.Text("Total orders"),
                    trailing=ft.Text(str(data["orders"])),
                ),

                ft.ListTile(
                    title=ft.Text("Pending orders"),
                    trailing=ft.Text(str(data["pending"])),
                ),

                ft.ListTile(
                    title=ft.Text("Paid order value"),
                    trailing=ft.Text(
                        f"₦{data['revenue']:,.2f}"
                    ),
                ),

                ft.ListTile(
                    title=ft.Text("Low-stock products"),
                    trailing=ft.Text(
                        str(data["low_stock"])
                    ),
                ),
            ]

            products.controls.clear()

            for product in pharmacy.admin_products():

                products.controls.append(
                    ft.ListTile(
                        title=ft.Text(product["name"]),

                        subtitle=ft.Text(
                            f"₦{float(product['price']):,.2f} · Stock {product['stock_quantity']} · {'Active' if product['is_active'] else 'Inactive'}"
                        ),
                    )
                )

            page.update()

        except Exception as ex:
            notify(page, str(ex), True)

    body = ft.Column(
        [
            ft.Text(
                "Business overview",
                size=22,
                weight=ft.FontWeight.BOLD,
            ),

            ft.Button(
                content="Refresh dashboard",
                on_click=refresh,
            ),

            summary,

            ft.Divider(),

            ft.Text(
                "Product catalogue",
                size=18,
                weight=ft.FontWeight.BOLD,
            ),

            products,

            ft.Text(
                "This dashboard is read-only for catalogue records in this release. Use Supabase dashboard with an authorized admin account for catalogue maintenance."
            ),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
    )

    app_shell(
        page,
        "Pharmacy administration",
        body,
        logout,
    )

    refresh()
