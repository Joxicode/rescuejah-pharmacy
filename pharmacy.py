
from datetime import date
from uuid import uuid4


class PharmacyService:
    """
    RescueJah Pharmacy database and business logic.

    Uses the existing Supabase project and pharmacy_-prefixed tables.
    Does not modify RescueJah Savings tables.
    """

    ORDER_STATUSES = (
        "pending",
        "confirmed",
        "processing",
        "ready",
        "shipped",
        "delivered",
        "cancelled",
    )

    PAYMENT_STATUSES = ("pending", "confirmed", "rejected")

    def __init__(self, client):
        self.db = client

    # =====================================================
    # INTERNAL HELPERS
    # =====================================================

    @staticmethod
    def _rows(response):
        data = getattr(response, "data", None)
        return data if isinstance(data, list) else []

    @staticmethod
    def _one(response):
        data = getattr(response, "data", None)

        if isinstance(data, list):
            return data[0] if data else None

        return data

    @staticmethod
    def _rpc_one(response):
        data = getattr(response, "data", None)

        if isinstance(data, list):
            return data[0] if data else None

        return data

    @staticmethod
    def _required(value, message):
        value = str(value or "").strip()

        if not value:
            raise ValueError(message)

        return value

    @staticmethod
    def _safe_float(value):
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _safe_int(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    def _profiles(self, ids):
        ids = list({str(i) for i in ids if i})

        if not ids:
            return {}

        rows = self._rows(
            self.db.table("pharmacy_profiles")
            .select("id,full_name,phone,address,role")
            .in_("id", ids)
            .execute()
        )

        return {str(p["id"]): p for p in rows if p.get("id")}

    def _current_user_id(self):
        """
        Read the authenticated Supabase user.
        Never accept a sender ID supplied by the UI.
        """

        response = self.db.auth.get_user()
        user = getattr(response, "user", None)

        if user is None:
            data = getattr(response, "data", None)

            if isinstance(data, dict):
                user = data.get("user")

        user_id = getattr(user, "id", None)

        if not user_id and isinstance(user, dict):
            user_id = user.get("id")

        if not user_id:
            raise PermissionError(
                "Your session has expired. Sign in again."
            )

        return str(user_id)

    # =====================================================
    # PRODUCTS AND CATEGORIES
    # =====================================================

    def products(self, search=""):
        query = (
            self.db.table("pharmacy_products")
            .select("*, pharmacy_categories(name)")
            .eq("is_active", True)
            .order("name")
        )

        if search and search.strip():
            query = query.ilike(
                "name",
                f"%{search.strip()}%"
            )

        return self._rows(query.execute())

    def categories(self):
        return self._rows(
            self.db.table("pharmacy_categories")
            .select("*")
            .order("name")
            .execute()
        )

    def diagnostic_services(self):
        return self._rows(
            self.db.table("pharmacy_diagnostic_services")
            .select("*")
            .eq("is_active", True)
            .order("name")
            .execute()
        )

    # =====================================================
    # CUSTOMER ORDERS
    # =====================================================

    def create_order(self, items, delivery_address, notes=""):
        if not items:
            raise ValueError("Your cart is empty.")

        address = self._required(
            delivery_address,
            "Enter a delivery address before placing the order."
        )

        clean_items = []

        for item in items:
            product_id = self._required(
                item.get("product_id"),
                "A cart item is missing its product ID."
            )

            try:
                quantity = int(item.get("quantity"))
            except (TypeError, ValueError):
                raise ValueError("Invalid product quantity.")

            if quantity < 1 or quantity > 100:
                raise ValueError(
                    "Product quantity must be between 1 and 100."
                )

            clean_items.append({
                "product_id": product_id,
                "quantity": quantity,
            })

        if len(clean_items) > 30:
            raise ValueError(
                "A maximum of 30 products can be ordered at once."
            )

        product_ids = [x["product_id"] for x in clean_items]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError(
                "Your cart contains duplicate products."
            )

        result = self.db.rpc(
            "pharmacy_create_order",
            {
                "p_items": clean_items,
                "p_delivery_address": address,
                "p_notes": (notes or "").strip(),
            }
        ).execute()

        order = self._rpc_one(result)

        if not order:
            raise RuntimeError("The order could not be created.")

        return order

    def customer_orders(self, user_id):
        return self._rows(
            self.db.table("pharmacy_orders")
            .select(
                "*, pharmacy_order_items(*, pharmacy_products(name))"
            )
            .eq("customer_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )

    def cancel_order(self, order_id):
        order_id = self._required(
            order_id,
            "Order ID is required."
        )

        result = self.db.rpc(
            "pharmacy_cancel_order",
            {"p_order_id": order_id}
        ).execute()

        return self._rpc_one(result)

    def update_order_status(self, order_id, status):
        if status not in self.ORDER_STATUSES:
            raise ValueError("Unknown order status.")

        result = (
            self.db.table("pharmacy_orders")
            .update({"status": status})
            .eq("id", order_id)
            .execute()
        )

        data = self._rows(result)

        if not data:
            raise PermissionError(
                "Order status was not saved. "
                "Check staff/admin permissions and migration 002."
            )

        return data

    def all_orders(self, limit=100):
        limit = max(1, min(int(limit), 500))

        rows = self._rows(
            self.db.table("pharmacy_orders")
            .select(
                "*, pharmacy_order_items(*, pharmacy_products(name))"
            )
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        profiles = self._profiles(
            [r.get("customer_id") for r in rows]
        )

        for row in rows:
            row["customer"] = profiles.get(
                str(row.get("customer_id")), {}
            )

        return rows

    # =====================================================
    # PRESCRIPTIONS
    # =====================================================

    def upload_prescription(
        self,
        user_id,
        file_path,
        file_name,
        content_type="application/octet-stream"
    ):
        allowed = {
            ".pdf": "application/pdf",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
        }

        if not file_name or "." not in file_name:
            raise ValueError(
                "Select a valid prescription file."
            )

        suffix = "." + file_name.rsplit(".", 1)[-1].lower()

        if suffix not in allowed:
            raise ValueError(
                "Upload a PDF, JPG or PNG prescription."
            )

        if content_type not in (
            "application/octet-stream",
            allowed[suffix],
        ):
            raise ValueError(
                "The selected file type is invalid."
            )

        with open(file_path, "rb") as stream:
            payload = stream.read(8 * 1024 * 1024 + 1)

        if not payload:
            raise ValueError(
                "The selected file is empty."
            )

        if len(payload) > 8 * 1024 * 1024:
            raise ValueError(
                "Prescription file must be 8 MB or smaller."
            )

        object_path = f"{user_id}/{uuid4().hex}{suffix}"

        self.db.storage.from_(
            "pharmacy-prescriptions"
        ).upload(
            object_path,
            payload,
            file_options={
                "content-type": allowed[suffix],
                "upsert": "false",
            }
        )

        try:
            self.db.table(
                "pharmacy_prescriptions"
            ).insert({
                "customer_id": user_id,
                "private_object_path": object_path,
            }).execute()

        except Exception:
            try:
                self.db.storage.from_(
                    "pharmacy-prescriptions"
                ).remove([object_path])
            except Exception:
                pass

            raise

        return object_path

    def prescription_signed_url(self, object_path):
        result = self.db.storage.from_(
            "pharmacy-prescriptions"
        ).create_signed_url(object_path, 300)

        if isinstance(result, dict):
            return (
                result.get("signedURL")
                or result.get("signedUrl")
            )

        return None

    def pharmacist_queue(self):
        rows = self._rows(
            self.db.table("pharmacy_prescriptions")
            .select("*")
            .eq("review_status", "pending")
            .order("created_at")
            .execute()
        )

        profiles = self._profiles(
            [r.get("customer_id") for r in rows]
        )

        for row in rows:
            row["pharmacy_profiles"] = profiles.get(
                str(row.get("customer_id")), {}
            )

        return rows

    def review_prescription(
        self,
        prescription_id,
        pharmacist_id,
        status,
        notes=""
    ):
        if status not in ("approved", "rejected"):
            raise ValueError(
                "Choose approved or rejected."
            )

        pharmacist_id = self._required(
            pharmacist_id,
            "Pharmacist account is required."
        )

        result = (
            self.db.table("pharmacy_prescriptions")
            .update({
                "review_status": status,
                "reviewed_by": pharmacist_id,
                "review_notes": (notes or "").strip(),
            })
            .eq("id", prescription_id)
            .eq("review_status", "pending")
            .execute()
        )

        data = self._rows(result)

        if not data:
            raise PermissionError(
                "Prescription review was not saved. "
                "Check pharmacist permissions and migration 001."
            )

        return data

    # =====================================================
    # PAYMENTS
    # =====================================================

    def submit_payment(self, order_id, payer_name, reference=""):
        order_id = self._required(
            order_id,
            "Order ID is required."
        )

        payer_name = self._required(
            payer_name,
            "Enter the account name you paid from."
        )

        result = self.db.rpc(
            "pharmacy_submit_payment",
            {
                "p_order_id": order_id,
                "p_payer_name": payer_name,
                "p_reference": (reference or "").strip(),
            }
        ).execute()

        payment = self._rpc_one(result)

        if not payment:
            raise RuntimeError(
                "Payment submission failed."
            )

        return payment

    def my_payments(self, user_id):
        return self._rows(
            self.db.table("pharmacy_payments")
            .select(
                "*, pharmacy_orders(total_amount,status)"
            )
            .eq("customer_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )

    def all_payments(self, limit=100):
        limit = max(1, min(int(limit), 500))

        rows = self._rows(
            self.db.table("pharmacy_payments")
            .select(
                "*, pharmacy_orders(id,total_amount,status,customer_id)"
            )
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )

        profiles = self._profiles(
            [r.get("customer_id") for r in rows]
        )

        for row in rows:
            order = row.get("pharmacy_orders") or {}

            customer_id = (
                row.get("customer_id")
                or order.get("customer_id")
            )

            row["customer"] = profiles.get(
                str(customer_id), {}
            )

        return rows

    def review_payment(self, payment_id, approved, note=""):
        payment_id = self._required(
            payment_id,
            "Payment ID is required."
        )

        result = self.db.rpc(
            "pharmacy_review_payment",
            {
                "p_payment_id": payment_id,
                "p_confirm": bool(approved),
                "p_note": (note or "").strip(),
            }
        ).execute()

        payment = self._rpc_one(result)

        if not payment:
            raise RuntimeError(
                "Payment review could not be completed."
            )

        return payment

    # =====================================================
    # DIAGNOSTIC BOOKINGS
    # =====================================================

    def book_diagnostic(
        self,
        customer_id,
        service_id,
        preferred_date,
        location,
        notes=""
    ):
        try:
            chosen = date.fromisoformat(
                str(preferred_date).strip()
            )
        except (ValueError, TypeError):
            raise ValueError(
                "Enter the date as YYYY-MM-DD."
            )

        if chosen < date.today():
            raise ValueError(
                "Choose today or a future date."
            )

        location = self._required(
            location,
            "Enter the diagnostic service location."
        )

        return self._rows(
            self.db.table(
                "pharmacy_diagnostic_bookings"
            ).insert({
                "customer_id": customer_id,
                "service_id": service_id,
                "preferred_date": chosen.isoformat(),
                "location": location,
                "notes": (notes or "").strip(),
                "status": "requested",
            }).execute()
        )

    def my_bookings(self, customer_id):
        return self._rows(
            self.db.table(
                "pharmacy_diagnostic_bookings"
            )
            .select(
                "*, pharmacy_diagnostic_services(name,price,provider_type)"
            )
            .eq("customer_id", customer_id)
            .order("created_at", desc=True)
            .execute()
        )

    # =====================================================
    # NOTIFICATIONS
    # =====================================================

    def notifications(self, user_id):
        return self._rows(
            self.db.table("pharmacy_notifications")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(100)
            .execute()
        )

    def unread_notifications(self, user_id):
        rows = self._rows(
            self.db.table("pharmacy_notifications")
            .select("id")
            .eq("user_id", user_id)
            .eq("is_read", False)
            .execute()
        )

        return len(rows)

    def mark_notifications_read(self, user_id):
        return self._rows(
            self.db.table("pharmacy_notifications")
            .update({"is_read": True})
            .eq("user_id", user_id)
            .eq("is_read", False)
            .execute()
        )

    def send_notification(self, title, body, user_id=None):
        title = self._required(
            title,
            "Enter a notification title."
        )

        result = self.db.rpc(
            "pharmacy_send_notification",
            {
                "p_title": title,
                "p_body": (body or "").strip(),
                "p_user": user_id,
            }
        ).execute()

        return getattr(result, "data", None)

    # =====================================================
    # SUPPORT CHAT
    # =====================================================

    def support_messages(self, customer_id):
        rows = self._rows(
            self.db.table("pharmacy_support_messages")
            .select("*")
            .eq("customer_id", customer_id)
            .order("created_at")
            .limit(300)
            .execute()
        )

        profiles = self._profiles(
            [r.get("sender_id") for r in rows]
        )

        for row in rows:
            row["sender"] = profiles.get(
                str(row.get("sender_id")), {}
            )

        return rows

    def unread_support_customer(self, customer_id):
        rows = self._rows(
            self.db.table("pharmacy_support_messages")
            .select("id")
            .eq("customer_id", customer_id)
            .eq("sender_role", "admin")
            .eq("is_read", False)
            .execute()
        )

        return len(rows)

    def mark_support_read_customer(self, customer_id):
        return self._rows(
            self.db.table("pharmacy_support_messages")
            .update({"is_read": True})
            .eq("customer_id", customer_id)
            .eq("sender_role", "admin")
            .eq("is_read", False)
            .execute()
        )

    def send_support_message(self, customer_id, body):
        body = self._required(
            body,
            "Enter a support message."
        )

        if len(body) > 2000:
            raise ValueError(
                "Message cannot exceed 2,000 characters."
            )

        return self._rows(
            self.db.table(
                "pharmacy_support_messages"
            ).insert({
                "customer_id": customer_id,
                "sender_id": customer_id,
                "sender_role": "customer",
                "body": body,
            }).execute()
        )

    def support_threads(self):
        rows = self._rows(
            self.db.table("pharmacy_support_messages")
            .select("*")
            .order("created_at", desc=True)
            .limit(1000)
            .execute()
        )

        profiles = self._profiles(
            [r.get("customer_id") for r in rows]
        )

        threads = {}

        for row in rows:
            customer_id = row.get("customer_id")

            if not customer_id:
                continue

            key = str(customer_id)

            if key not in threads:
                customer = profiles.get(key, {})

                threads[key] = {
                    "customer_id": customer_id,
                    "customer": customer,
                    "name": (
                        customer.get("full_name")
                        or customer.get("phone")
                        or "Customer"
                    ),
                    "messages": [],
                    "unread": 0,
                    "last_message": row,
                    "last_body": row.get("body") or "",
                    "last_at": row.get("created_at"),
                    "created_at": row.get("created_at"),
                }

            thread = threads[key]
            thread["messages"].append(row)

            if (
                row.get("sender_role") == "customer"
                and not row.get("is_read")
            ):
                thread["unread"] += 1

        return list(threads.values())

    def unread_support_admin(self):
        rows = self._rows(
            self.db.table("pharmacy_support_messages")
            .select("id")
            .eq("sender_role", "customer")
            .eq("is_read", False)
            .execute()
        )

        return len(rows)

    def mark_thread_read_admin(self, customer_id):
        return self._rows(
            self.db.table(
                "pharmacy_support_messages"
            )
            .update({"is_read": True})
            .eq("customer_id", customer_id)
            .eq("sender_role", "customer")
            .eq("is_read", False)
            .execute()
        )

    def admin_reply(self, customer_id, body):
        """
        The UI must call:
            pharmacy.admin_reply(customer_id, body)

        Sender identity comes from the authenticated session.
        """

        body = self._required(
            body,
            "Enter a reply."
        )

        if len(body) > 2000:
            raise ValueError(
                "Message cannot exceed 2,000 characters."
            )

        sender_id = self._current_user_id()

        return self._rows(
            self.db.table(
                "pharmacy_support_messages"
            ).insert({
                "customer_id": customer_id,
                "sender_id": sender_id,
                "sender_role": "admin",
                "body": body,
            }).execute()
        )

    # =====================================================
    # REMINDERS
    # =====================================================

    def reminders(self, user_id):
        return self._rows(
            self.db.table("pharmacy_reminders")
            .select("*")
            .eq("user_id", user_id)
            .order("remind_time")
            .execute()
        )

    def add_reminder(self, user_id, title, remind_time, note=""):
        title = self._required(
            title,
            "Enter a reminder title."
        )

        remind_time = self._required(
            remind_time,
            "Enter a reminder time."
        )

        if len(title) > 150:
            raise ValueError(
                "Reminder title is too long."
            )

        return self._rows(
            self.db.table("pharmacy_reminders")
            .insert({
                "user_id": user_id,
                "title": title,
                "note": (note or "").strip(),
                "remind_time": remind_time,
                "is_active": True,
            }).execute()
        )

    def set_reminder_active(self, reminder_id, value):
        return self._rows(
            self.db.table("pharmacy_reminders")
            .update({"is_active": bool(value)})
            .eq("id", reminder_id)
            .execute()
        )

    def delete_reminder(self, reminder_id):
        return self._rows(
            self.db.table("pharmacy_reminders")
            .delete()
            .eq("id", reminder_id)
            .execute()
        )

    # =====================================================
    # CUSTOMER PROFILES
    # =====================================================

    def update_profile(
        self,
        user_id,
        full_name,
        phone,
        address=""
    ):
        full_name = self._required(
            full_name,
            "Enter your full name."
        )

        if len(full_name) > 150:
            raise ValueError("Name is too long.")

        if phone and len(phone.strip()) > 30:
            raise ValueError("Phone number is too long.")

        result = (
            self.db.table("pharmacy_profiles")
            .update({
                "full_name": full_name,
                "phone": (phone or "").strip(),
                "address": (address or "").strip(),
            })
            .eq("id", user_id)
            .execute()
        )

        profile = self._one(result)

        if not profile:
            raise PermissionError(
                "Profile was not updated. Check your account permissions."
            )

        return profile

    # =====================================================
    # ADMIN DASHBOARD
    # =====================================================

    def admin_summary(self):
        """
        Returns every metric required by the admin dashboard.

        Expected dashboard keys:
            orders
            pending
            revenue
            customers
            pending_payments
            unread_support
            low_stock
        """

        orders = self._rows(
            self.db.table("pharmacy_orders")
            .select(
                "id,status,payment_status,total_amount"
            )
            .execute()
        )

        products = self._rows(
            self.db.table("pharmacy_products")
            .select("id,stock_quantity")
            .eq("is_active", True)
            .execute()
        )

        payments = self._rows(
            self.db.table("pharmacy_payments")
            .select("id,status")
            .eq("status", "pending")
            .execute()
        )

        customers = self._rows(
            self.db.table("pharmacy_profiles")
            .select("id")
            .eq("role", "customer")
            .execute()
        )

        unread_support = self.unread_support_admin()

        return {
            "orders": len(orders),

            "pending": sum(
                1 for order in orders
                if order.get("status") == "pending"
            ),

            "revenue": sum(
                self._safe_float(order.get("total_amount"))
                for order in orders
                if order.get("payment_status") in (
                    "paid",
                    "confirmed",
                )
            ),

            "customers": len(customers),

            "pending_payments": len(payments),

            "unread_support": unread_support,

            "low_stock": sum(
                1 for product in products
                if self._safe_int(
                    product.get("stock_quantity")
                ) <= 5
            ),
        }

    def admin_products(self):
        return self._rows(
            self.db.table("pharmacy_products")
            .select("*")
            .order("name")
            .execute()
        )

    def customers(self):
        customers = self._rows(
            self.db.table("pharmacy_profiles")
            .select(
                "id,full_name,phone,address,role,created_at"
            )
            .eq("role", "customer")
            .order("created_at", desc=True)
            .execute()
        )

        orders = self._rows(
            self.db.table("pharmacy_orders")
            .select("customer_id,total_amount,payment_status")
            .execute()
        )

        customer_stats = {}

        for order in orders:
            customer_id = order.get("customer_id")

            if not customer_id:
                continue

            key = str(customer_id)

            if key not in customer_stats:
                customer_stats[key] = {
                    "orders": 0,
                    "spent": 0.0,
                }

            customer_stats[key]["orders"] += 1

            if order.get("payment_status") in (
                "paid",
                "confirmed",
            ):
                customer_stats[key]["spent"] += (
                    self._safe_float(
                        order.get("total_amount")
                    )
                )

        for customer in customers:
            stats = customer_stats.get(
                str(customer.get("id")),
                {"orders": 0, "spent": 0.0}
            )

            customer["orders"] = stats["orders"]
            customer["spent"] = stats["spent"]

        return customers

    def save_product(self, data, product_id=None):
        name = self._required(
            data.get("name"),
            "Enter the product name."
        )

        if len(name) > 200:
            raise ValueError(
                "Product name is too long."
            )

        try:
            price = round(
                float(
                    str(data.get("price")).replace(",", "")
                ),
                2
            )
        except (TypeError, ValueError):
            raise ValueError(
                "Enter a valid product price."
            )

        try:
            stock = int(
                str(
                    data.get("stock_quantity") or 0
                ).strip()
            )
        except (TypeError, ValueError):
            raise ValueError(
                "Stock must be a whole number."
            )

        if price < 0 or stock < 0:
            raise ValueError(
                "Price and stock cannot be negative."
            )

        if stock > 2147483647:
            raise ValueError(
                "Stock quantity is too large."
            )

        clean = {
            "name": name,
            "description": (
                data.get("description") or ""
            ).strip(),
            "price": price,
            "stock_quantity": stock,
            "requires_prescription": bool(
                data.get("requires_prescription")
            ),
            "is_active": bool(
                data.get("is_active", True)
            ),
        }

        category_id = data.get("category_id")

        if category_id:
            clean["category_id"] = category_id

        table = self.db.table("pharmacy_products")

        if product_id:
            result = (
                table.update(clean)
                .eq("id", product_id)
                .execute()
            )
        else:
            result = table.insert(clean).execute()

        saved = self._rows(result)

        if not saved:
            raise PermissionError(
                "Product was not saved. "
                "Only administrator accounts can manage products."
            )

        return saved
