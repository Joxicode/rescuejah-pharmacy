from app.services.db import get_supabase

class PharmacyService:
    def __init__(self):
        self._client = None

    @property
    def db(self):
        if self._client is None:
            self._client = get_supabase()
        return self._client

    def products(self, search=""):
        query = self.db.table("products").select("*").eq("is_active", True).order("name")
        if search.strip():
            query = query.ilike("name", f"%{search.strip()}%")
        return query.execute().data or []

    def categories(self):
        return self.db.table("categories").select("*").order("name").execute().data or []

    def create_order(self, user_id, items, delivery_address, notes=""):
        if not items:
            raise ValueError("Your cart is empty.")
        rows = []
        total = 0
        for item in items:
            product = self.db.table("products").select("*").eq("id", item["product_id"]).single().execute().data
            qty = int(item["quantity"])
            if qty < 1 or product["stock_quantity"] < qty:
                raise ValueError(f"Insufficient stock for {product['name']}.")
            price = float(product["price"])
            total += price * qty
            rows.append({"product_id": product["id"], "quantity": qty, "unit_price": price})
        order = self.db.table("orders").insert({
            "customer_id": user_id, "total_amount": total,
            "delivery_address": delivery_address, "notes": notes,
            "status": "pending", "payment_status": "unpaid"
        }).execute().data[0]
        for row in rows:
            row["order_id"] = order["id"]
        self.db.table("order_items").insert(rows).execute()
        return order

    def customer_orders(self, user_id):
        return self.db.table("orders").select("*, order_items(*, products(name))").eq("customer_id", user_id).order("created_at", desc=True).execute().data or []

    def pharmacist_queue(self):
        return self.db.table("prescriptions").select("*, profiles(full_name, phone)").eq("review_status", "pending").order("created_at").execute().data or []

    def review_prescription(self, prescription_id, pharmacist_id, status, notes=""):
        if status not in ("approved", "rejected", "more_information"):
            raise ValueError("Invalid review status.")
        return self.db.table("prescriptions").update({
            "review_status": status, "reviewed_by": pharmacist_id, "review_notes": notes
        }).eq("id", prescription_id).execute().data

    def admin_summary(self):
        orders = self.db.table("orders").select("id,status,payment_status,total_amount").execute().data or []
        products = self.db.table("products").select("id,stock_quantity").eq("is_active", True).execute().data or []
        pending = sum(1 for x in orders if x["status"] == "pending")
        revenue = sum(float(x["total_amount"] or 0) for x in orders if x["payment_status"] == "paid")
        low_stock = sum(1 for x in products if int(x["stock_quantity"] or 0) <= 5)
        return {"orders": len(orders), "pending": pending, "revenue": revenue, "low_stock": low_stock}

    def diagnostic_services(self):
        return self.db.table("diagnostic_services").select("*").eq("is_active", True).order("name").execute().data or []

    def book_diagnostic(self, customer_id, service_id, preferred_date, location, notes=""):
        return self.db.table("diagnostic_bookings").insert({
            "customer_id": customer_id, "service_id": service_id,
            "preferred_date": preferred_date, "location": location,
            "notes": notes, "status": "requested"
        }).execute().data
