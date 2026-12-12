from datetime import date
from uuid import uuid4

class PharmacyService:
    def __init__(self, client):
        self.db = client

    def products(self, search=''):
        q = (self.db.table('pharmacy_products').select('*, pharmacy_categories(name)')
             .eq('is_active', True).order('name'))
        if search and search.strip():
            q = q.ilike('name', f"%{search.strip()}%")
        return q.execute().data or []

    def categories(self):
        return self.db.table('pharmacy_categories').select('*').order('name').execute().data or []

    def create_order(self, items, delivery_address, notes=''):
        if not items:
            raise ValueError('Your cart is empty.')
        if not delivery_address or not delivery_address.strip():
            raise ValueError('Enter a delivery address before placing the order.')
        # The RPC validates prices and stock and writes order + items atomically.
        result = self.db.rpc('pharmacy_create_order', {
            'p_items': items,
            'p_delivery_address': delivery_address.strip(),
            'p_notes': (notes or '').strip(),
        }).execute()
        order = result.data
        if isinstance(order, list):
            order = order[0] if order else None
        if not order:
            raise RuntimeError('The order could not be created. Please try again.')
        return order

    def customer_orders(self, user_id):
        return (self.db.table('pharmacy_orders')
                .select('*, pharmacy_order_items(*, pharmacy_products(name))')
                .eq('customer_id', user_id).order('created_at', desc=True).execute().data or [])

    def upload_prescription(self, user_id, file_path, file_name, content_type='application/octet-stream'):
        allowed = {'.pdf', '.jpg', '.jpeg', '.png'}
        suffix = '.' + file_name.rsplit('.', 1)[-1].lower() if '.' in file_name else ''
        if suffix not in allowed:
            raise ValueError('Upload a PDF, JPG or PNG prescription file.')
        with open(file_path, 'rb') as stream:
            payload = stream.read(8 * 1024 * 1024 + 1)
        if len(payload) > 8 * 1024 * 1024:
            raise ValueError('Prescription file must be 8 MB or smaller.')
        object_path = f'{user_id}/{uuid4().hex}{suffix}'
        self.db.storage.from_('pharmacy-prescriptions').upload(
            object_path, payload,
            file_options={'content-type': content_type, 'upsert': 'false'}
        )
        self.db.table('pharmacy_prescriptions').insert({
            'customer_id': user_id, 'private_object_path': object_path
        }).execute()
        return object_path

    def prescription_signed_url(self, object_path):
        result = self.db.storage.from_('pharmacy-prescriptions').create_signed_url(object_path, 300)
        return result.get('signedURL') or result.get('signedUrl') if isinstance(result, dict) else None

    def _profiles(self, ids):
        ids = list({i for i in ids if i})
        if not ids:
            return {}
        try:
            data = (self.db.table('pharmacy_profiles').select('id,full_name,phone')
                    .in_('id', ids).execute().data or [])
        except Exception:
            return {}
        return {p['id']: p for p in data}

    def pharmacist_queue(self):
        rows = (self.db.table('pharmacy_prescriptions').select('*')
                .eq('review_status', 'pending').order('created_at').execute().data or [])
        names = self._profiles([r.get('customer_id') for r in rows])
        for r in rows:
            r['pharmacy_profiles'] = names.get(r.get('customer_id'), {})
        return rows

    def review_prescription(self, prescription_id, pharmacist_id, status, notes=''):
        if status not in ('approved', 'rejected'):
            raise ValueError('Choose approved or rejected.')
        data = (self.db.table('pharmacy_prescriptions').update({
            'review_status': status, 'reviewed_by': pharmacist_id,
            'review_notes': (notes or '').strip()
        }).eq('id', prescription_id).execute().data)
        if not data:
            # RLS silently filters rows you may not update; do not report success.
            raise PermissionError('Review was not saved. Your account may not be allowed to review prescriptions.')
        return data

    def diagnostic_services(self):
        return (self.db.table('pharmacy_diagnostic_services').select('*')
                .eq('is_active', True).order('name').execute().data or [])

    def book_diagnostic(self, customer_id, service_id, preferred_date, location, notes=''):
        try:
            chosen = date.fromisoformat(str(preferred_date).strip())
        except ValueError:
            raise ValueError('Enter the date as YYYY-MM-DD.')
        if chosen < date.today():
            raise ValueError('Choose today or a future date.')
        location = location or ''
        notes = notes or ''
        return self.db.table('pharmacy_diagnostic_bookings').insert({
            'customer_id': customer_id, 'service_id': service_id,
            'preferred_date': chosen.isoformat(), 'location': location.strip(),
            'notes': notes.strip(), 'status': 'requested'
        }).execute().data

    def admin_summary(self):
        orders = self.db.table('pharmacy_orders').select('id,status,payment_status,total_amount').execute().data or []
        products = self.db.table('pharmacy_products').select('id,stock_quantity').eq('is_active', True).execute().data or []
        return {
            'orders': len(orders),
            'pending': sum(1 for x in orders if x.get('status') == 'pending'),
            'revenue': sum(float(x.get('total_amount') or 0) for x in orders if x.get('payment_status') == 'paid'),
            'low_stock': sum(1 for x in products if int(x.get('stock_quantity') or 0) <= 5),
        }

    def admin_products(self):
        return self.db.table('pharmacy_products').select('*').order('name').execute().data or []

    ORDER_STATUSES = ('pending', 'confirmed', 'dispatched', 'delivered', 'cancelled')

    def all_orders(self, limit=100):
        rows = (self.db.table('pharmacy_orders')
                .select('*, pharmacy_order_items(*, pharmacy_products(name))')
                .order('created_at', desc=True).limit(limit).execute().data or [])
        names = self._profiles([r.get('customer_id') for r in rows])
        for r in rows:
            r['customer'] = names.get(r.get('customer_id'), {})
        return rows

    def update_order_status(self, order_id, status):
        if status not in self.ORDER_STATUSES:
            raise ValueError('Unknown order status.')
        data = (self.db.table('pharmacy_orders').update({'status': status})
                .eq('id', order_id).execute().data)
        if not data:
            raise PermissionError('Status was not saved. Only staff/admin accounts can update orders (run migration 002).')
        return data

    def save_product(self, data, product_id=None):
        name = (data.get('name') or '').strip()
        if not name:
            raise ValueError('Enter the product name.')
        try:
            price = round(float(str(data.get('price')).replace(',', '')), 2)
        except (TypeError, ValueError):
            raise ValueError('Enter a valid price.')
        try:
            stock = int(str(data.get('stock_quantity') or 0).strip())
        except ValueError:
            raise ValueError('Stock must be a whole number.')
        if price < 0 or stock < 0:
            raise ValueError('Price and stock cannot be negative.')
        clean = {
            'name': name,
            'description': (data.get('description') or '').strip(),
            'price': price,
            'stock_quantity': stock,
            'requires_prescription': bool(data.get('requires_prescription')),
            'is_active': bool(data.get('is_active', True)),
        }
        table = self.db.table('pharmacy_products')
        result = (table.update(clean).eq('id', product_id) if product_id else table.insert(clean)).execute().data
        if not result:
            raise PermissionError('Product was not saved. Only admin accounts can edit the catalogue (run migration 002).')
        return result
