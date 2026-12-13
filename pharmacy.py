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

    def _count(self, table, **eq):
        q = self.db.table(table).select('id', count='exact')
        for k, v in eq.items():
            q = q.eq(k, v)
        try:
            return q.limit(1).execute().count or 0
        except Exception:
            return 0

    def admin_summary(self):
        orders = self.db.table('pharmacy_orders').select('id,status,payment_status,total_amount').execute().data or []
        products = self.db.table('pharmacy_products').select('id,stock_quantity').eq('is_active', True).execute().data or []
        return {
            'orders': len(orders),
            'pending': sum(1 for x in orders if x.get('status') == 'pending'),
            'revenue': sum(float(x.get('total_amount') or 0) for x in orders if x.get('payment_status') == 'paid'),
            'low_stock': sum(1 for x in products if int(x.get('stock_quantity') or 0) <= 5),
            'pending_payments': self._count('pharmacy_payments', status='pending'),
            'customers': self._count('pharmacy_profiles', role='customer'),
            'unread_support': self.unread_support_admin(),
            'new_bookings': self._count('pharmacy_diagnostic_bookings', status='requested'),
        }

    def admin_products(self):
        return self.db.table('pharmacy_products').select('*').order('name').execute().data or []

    ORDER_STATUSES = ('pending', 'confirmed', 'processing', 'ready', 'shipped', 'dispatched', 'delivered', 'cancelled')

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

    # ------------------------------------------------------------ customer: payments, history
    def my_payments(self, user_id):
        return (self.db.table('pharmacy_payments').select('*').eq('customer_id', user_id)
                .order('created_at', desc=True).execute().data or [])

    def submit_payment(self, order_id, payer_name, reference=''):
        payer_name = (payer_name or '').strip()
        if len(payer_name) < 2:
            raise ValueError('Enter the account name you paid from.')
        return self.db.rpc('pharmacy_submit_payment', {
            'p_order_id': order_id, 'p_payer_name': payer_name,
            'p_reference': (reference or '').strip(),
        }).execute().data

    def cancel_order(self, order_id):
        return self.db.rpc('pharmacy_cancel_order', {'p_order_id': order_id}).execute().data

    def my_bookings(self, user_id):
        try:
            return (self.db.table('pharmacy_diagnostic_bookings')
                    .select('*, pharmacy_diagnostic_services(name)').eq('customer_id', user_id)
                    .order('created_at', desc=True).execute().data or [])
        except Exception:
            return (self.db.table('pharmacy_diagnostic_bookings').select('*').eq('customer_id', user_id)
                    .order('created_at', desc=True).execute().data or [])

    # ------------------------------------------------------------ notifications
    def notifications(self, user_id, limit=50):
        return (self.db.table('pharmacy_notifications').select('*').eq('user_id', user_id)
                .order('created_at', desc=True).limit(limit).execute().data or [])

    def unread_notifications(self, user_id):
        return self._count('pharmacy_notifications', user_id=user_id, is_read=False)

    def mark_notifications_read(self, user_id):
        self.db.table('pharmacy_notifications').update({'is_read': True}) \
            .eq('user_id', user_id).eq('is_read', False).execute()

    def send_notification(self, title, body, customer_id=None):
        title, body = (title or '').strip(), (body or '').strip()
        if len(title) < 2:
            raise ValueError('Enter a title.')
        if not body:
            raise ValueError('Enter a message.')
        return self.db.rpc('pharmacy_send_notification', {
            'p_title': title, 'p_body': body, 'p_user': customer_id}).execute().data

    # ------------------------------------------------------------ reminders
    def reminders(self, user_id):
        return (self.db.table('pharmacy_reminders').select('*').eq('user_id', user_id)
                .order('remind_time').execute().data or [])

    @staticmethod
    def parse_time(text):
        """Accepts 08:30, 8:30, 8:30 pm, 8pm, 20:15 and returns 'HH:MM'."""
        import re
        m = re.fullmatch(r'\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\s*', str(text or ''), re.IGNORECASE)
        if not m:
            raise ValueError('Enter the time like 08:30, 8:30 pm or 20:15.')
        hour, minute, ampm = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or '').lower()
        if ampm:
            if not 1 <= hour <= 12:
                raise ValueError('With am/pm the hour must be between 1 and 12.')
            hour = (hour % 12) + (12 if ampm == 'pm' else 0)
        if hour > 23 or minute > 59:
            raise ValueError('That is not a valid time.')
        return f'{hour:02d}:{minute:02d}'

    def add_reminder(self, user_id, title, remind_time, note=''):
        title = (title or '').strip()
        if not title:
            raise ValueError('Enter what to be reminded about.')
        at = self.parse_time(remind_time)
        data = self.db.table('pharmacy_reminders').insert({
            'user_id': user_id, 'title': title[:120], 'note': (note or '').strip()[:300],
            'remind_time': at}).execute().data
        if not data:
            raise PermissionError('The reminder was not saved. Run migration 003 in Supabase.')
        return data

    def set_reminder_active(self, reminder_id, active):
        return self.db.table('pharmacy_reminders').update({'is_active': bool(active)}) \
            .eq('id', reminder_id).execute().data

    def delete_reminder(self, reminder_id):
        return self.db.table('pharmacy_reminders').delete().eq('id', reminder_id).execute().data

    # ------------------------------------------------------------ support chat
    def support_messages(self, customer_id):
        return (self.db.table('pharmacy_support_messages').select('*').eq('customer_id', customer_id)
                .order('created_at').limit(300).execute().data or [])

    def send_support_message(self, user_id, body):
        body = (body or '').strip()
        if not body:
            raise ValueError('Type a message first.')
        return self.db.table('pharmacy_support_messages').insert({
            'customer_id': user_id, 'sender_id': user_id, 'sender_role': 'customer',
            'body': body[:2000]}).execute().data

    def unread_support_customer(self, user_id):
        return self._count('pharmacy_support_messages', customer_id=user_id, sender_role='admin', is_read=False)

    def mark_support_read_customer(self, user_id):
        self.db.table('pharmacy_support_messages').update({'is_read': True}) \
            .eq('customer_id', user_id).eq('sender_role', 'admin').eq('is_read', False).execute()

    def update_profile(self, user_id, full_name, phone, address):
        full_name = (full_name or '').strip()
        if len(full_name) < 2:
            raise ValueError('Enter your full name.')
        data = (self.db.table('pharmacy_profiles').update({
            'full_name': full_name, 'phone': (phone or '').strip() or None,
            'address': (address or '').strip() or None}).eq('id', user_id).execute().data)
        if not data:
            raise PermissionError('Profile was not saved (run migration 003).')
        return data[0]

    # ------------------------------------------------------------ admin: payments, customers, support
    def all_payments(self, limit=100):
        rows = (self.db.table('pharmacy_payments').select('*').order('created_at', desc=True)
                .limit(limit).execute().data or [])
        names = self._profiles([r.get('customer_id') for r in rows])
        for r in rows:
            r['customer'] = names.get(r.get('customer_id'), {})
        return rows

    def review_payment(self, payment_id, confirm, note=''):
        return self.db.rpc('pharmacy_review_payment', {
            'p_payment_id': payment_id, 'p_confirm': bool(confirm),
            'p_note': (note or '').strip()}).execute().data

    def customers(self):
        profiles = (self.db.table('pharmacy_profiles').select('*').eq('role', 'customer')
                    .order('full_name').execute().data or [])
        orders = (self.db.table('pharmacy_orders').select('customer_id,total_amount,payment_status,status')
                  .execute().data or [])
        stats = {}
        for o in orders:
            s = stats.setdefault(o.get('customer_id'), {'orders': 0, 'spent': 0.0})
            s['orders'] += 1
            if o.get('payment_status') == 'paid':
                s['spent'] += float(o.get('total_amount') or 0)
        for p in profiles:
            s = stats.get(p['id'], {'orders': 0, 'spent': 0.0})
            p['orders'], p['spent'] = s['orders'], s['spent']
        return profiles

    def support_threads(self):
        rows = (self.db.table('pharmacy_support_messages').select('*')
                .order('created_at', desc=True).limit(500).execute().data or [])
        threads = {}
        for r in rows:
            t = threads.setdefault(r['customer_id'], {
                'customer_id': r['customer_id'], 'last_body': r['body'], 'last_at': r['created_at'],
                'last_role': r['sender_role'], 'unread': 0})
            if r['sender_role'] == 'customer' and not r.get('is_read'):
                t['unread'] += 1
        names = self._profiles(list(threads))
        out = list(threads.values())
        for t in out:
            t['name'] = (names.get(t['customer_id']) or {}).get('full_name') or 'Customer'
        return out  # already newest first

    def unread_support_admin(self):
        return self._count('pharmacy_support_messages', sender_role='customer', is_read=False)

    def mark_thread_read_admin(self, customer_id):
        self.db.table('pharmacy_support_messages').update({'is_read': True}) \
            .eq('customer_id', customer_id).eq('sender_role', 'customer').eq('is_read', False).execute()

    def admin_reply(self, customer_id, body, admin_id=None):
        body = (body or '').strip()
        if not body:
            raise ValueError('Type a reply first.')
        if not admin_id:
            admin_id = self.db.auth.get_user().user.id
        return self.db.table('pharmacy_support_messages').insert({
            'customer_id': customer_id, 'sender_id': admin_id, 'sender_role': 'admin',
            'body': body[:2000]}).execute().data

    # ------------------------------------------------------------ admin: diagnostic bookings
    BOOKING_STATUSES = ('requested', 'confirmed', 'completed', 'cancelled')

    def all_bookings(self, limit=200):
        table = self.db.table('pharmacy_diagnostic_bookings')
        try:
            rows = (table.select('*, pharmacy_diagnostic_services(name)')
                    .order('created_at', desc=True).limit(limit).execute().data or [])
        except Exception:
            rows = table.select('*').limit(limit).execute().data or []
        names = self._profiles([r.get('customer_id') for r in rows])
        for r in rows:
            r['customer'] = names.get(r.get('customer_id'), {})
        return rows

    def update_booking_status(self, booking_id, status):
        if status not in self.BOOKING_STATUSES:
            raise ValueError('Unknown booking status.')
        data = (self.db.table('pharmacy_diagnostic_bookings').update({'status': status})
                .eq('id', booking_id).execute().data)
        if not data:
            raise PermissionError('Booking was not updated. Run migration 004 so staff can manage bookings.')
        return data
