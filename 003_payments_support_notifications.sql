-- Run ONCE in the Supabase SQL Editor (after 001 and 002).
-- Adds: bank-transfer payments, in-app notifications, support chat, reminders,
-- profile address, and order status triggers (notify customer, restore stock on cancel).

-- ---------------------------------------------------------------- helpers
CREATE OR REPLACE FUNCTION public.pharmacy_is_team()
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.pharmacy_profiles
        WHERE id = (SELECT auth.uid()) AND role IN ('admin', 'pharmacist', 'staff')
    );
$$;
REVOKE ALL ON FUNCTION public.pharmacy_is_team() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.pharmacy_is_team() TO authenticated;

-- ---------------------------------------------------------------- profile: address + safe self-edit
ALTER TABLE public.pharmacy_profiles ADD COLUMN IF NOT EXISTS address TEXT;

-- Users may edit ONLY name, phone and address of their own row (never their role).
REVOKE UPDATE ON public.pharmacy_profiles FROM authenticated;
GRANT UPDATE (full_name, phone, address) ON public.pharmacy_profiles TO authenticated;
DROP POLICY IF EXISTS pharmacy_profiles_self_update ON public.pharmacy_profiles;
CREATE POLICY pharmacy_profiles_self_update ON public.pharmacy_profiles
    FOR UPDATE TO authenticated
    USING (id = (SELECT auth.uid()))
    WITH CHECK (id = (SELECT auth.uid()));

-- ---------------------------------------------------------------- payments (manual bank transfer)
CREATE TABLE IF NOT EXISTS public.pharmacy_payments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES public.pharmacy_orders(id) ON DELETE CASCADE,
    customer_id UUID NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    method TEXT NOT NULL DEFAULT 'bank_transfer',
    payer_name TEXT,
    reference TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'rejected')),
    admin_note TEXT,
    reviewed_by UUID,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pharmacy_payments_order_idx ON public.pharmacy_payments (order_id);
CREATE INDEX IF NOT EXISTS pharmacy_payments_customer_idx ON public.pharmacy_payments (customer_id, created_at DESC);
ALTER TABLE public.pharmacy_payments ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.pharmacy_payments FROM anon, authenticated;
GRANT SELECT ON public.pharmacy_payments TO authenticated;
DROP POLICY IF EXISTS pharmacy_payments_select ON public.pharmacy_payments;
CREATE POLICY pharmacy_payments_select ON public.pharmacy_payments
    FOR SELECT TO authenticated
    USING (customer_id = (SELECT auth.uid()) OR (SELECT public.pharmacy_is_team()));

-- ---------------------------------------------------------------- notifications
CREATE TABLE IF NOT EXISTS public.pharmacy_notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pharmacy_notifications_user_idx ON public.pharmacy_notifications (user_id, created_at DESC);
ALTER TABLE public.pharmacy_notifications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.pharmacy_notifications FROM anon, authenticated;
GRANT SELECT ON public.pharmacy_notifications TO authenticated;
GRANT UPDATE (is_read) ON public.pharmacy_notifications TO authenticated;
DROP POLICY IF EXISTS pharmacy_notifications_select ON public.pharmacy_notifications;
CREATE POLICY pharmacy_notifications_select ON public.pharmacy_notifications
    FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));
DROP POLICY IF EXISTS pharmacy_notifications_mark_read ON public.pharmacy_notifications;
CREATE POLICY pharmacy_notifications_mark_read ON public.pharmacy_notifications
    FOR UPDATE TO authenticated
    USING (user_id = (SELECT auth.uid()))
    WITH CHECK (user_id = (SELECT auth.uid()));

-- ---------------------------------------------------------------- support chat
CREATE TABLE IF NOT EXISTS public.pharmacy_support_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL,
    sender_id UUID NOT NULL,
    sender_role TEXT NOT NULL CHECK (sender_role IN ('customer', 'admin')),
    body TEXT NOT NULL CHECK (length(trim(body)) BETWEEN 1 AND 2000),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,   -- read by the recipient
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pharmacy_support_customer_idx ON public.pharmacy_support_messages (customer_id, created_at);
ALTER TABLE public.pharmacy_support_messages ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.pharmacy_support_messages FROM anon, authenticated;
GRANT SELECT, INSERT ON public.pharmacy_support_messages TO authenticated;
GRANT UPDATE (is_read) ON public.pharmacy_support_messages TO authenticated;

DROP POLICY IF EXISTS pharmacy_support_select ON public.pharmacy_support_messages;
CREATE POLICY pharmacy_support_select ON public.pharmacy_support_messages
    FOR SELECT TO authenticated
    USING (customer_id = (SELECT auth.uid()) OR (SELECT public.pharmacy_is_team()));

DROP POLICY IF EXISTS pharmacy_support_insert_customer ON public.pharmacy_support_messages;
CREATE POLICY pharmacy_support_insert_customer ON public.pharmacy_support_messages
    FOR INSERT TO authenticated
    WITH CHECK (customer_id = (SELECT auth.uid()) AND sender_id = (SELECT auth.uid()) AND sender_role = 'customer');

DROP POLICY IF EXISTS pharmacy_support_insert_team ON public.pharmacy_support_messages;
CREATE POLICY pharmacy_support_insert_team ON public.pharmacy_support_messages
    FOR INSERT TO authenticated
    WITH CHECK ((SELECT public.pharmacy_is_team()) AND sender_id = (SELECT auth.uid()) AND sender_role = 'admin');

DROP POLICY IF EXISTS pharmacy_support_read_customer ON public.pharmacy_support_messages;
CREATE POLICY pharmacy_support_read_customer ON public.pharmacy_support_messages
    FOR UPDATE TO authenticated
    USING (customer_id = (SELECT auth.uid()) AND sender_role = 'admin')
    WITH CHECK (customer_id = (SELECT auth.uid()) AND sender_role = 'admin');

DROP POLICY IF EXISTS pharmacy_support_read_team ON public.pharmacy_support_messages;
CREATE POLICY pharmacy_support_read_team ON public.pharmacy_support_messages
    FOR UPDATE TO authenticated
    USING ((SELECT public.pharmacy_is_team()) AND sender_role = 'customer')
    WITH CHECK ((SELECT public.pharmacy_is_team()) AND sender_role = 'customer');

-- ---------------------------------------------------------------- reminders
CREATE TABLE IF NOT EXISTS public.pharmacy_reminders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    remind_time TIME NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS pharmacy_reminders_user_idx ON public.pharmacy_reminders (user_id, remind_time);
ALTER TABLE public.pharmacy_reminders ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.pharmacy_reminders FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.pharmacy_reminders TO authenticated;
DROP POLICY IF EXISTS pharmacy_reminders_own ON public.pharmacy_reminders;
CREATE POLICY pharmacy_reminders_own ON public.pharmacy_reminders
    FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid()))
    WITH CHECK (user_id = (SELECT auth.uid()));

-- ---------------------------------------------------------------- payment functions
CREATE OR REPLACE FUNCTION public.pharmacy_submit_payment(
    p_order_id UUID, p_payer_name TEXT, p_reference TEXT DEFAULT ''
) RETURNS JSONB
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
    v_user UUID := auth.uid();
    v_order public.pharmacy_orders%ROWTYPE;
    v_id UUID;
BEGIN
    IF v_user IS NULL THEN RAISE EXCEPTION 'Authentication required.'; END IF;
    IF p_payer_name IS NULL OR length(trim(p_payer_name)) < 2 THEN
        RAISE EXCEPTION 'Enter the account name you paid from.';
    END IF;
    SELECT * INTO v_order FROM public.pharmacy_orders
    WHERE id = p_order_id AND customer_id = v_user FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Order not found.'; END IF;
    IF v_order.status = 'cancelled' THEN RAISE EXCEPTION 'This order was cancelled.'; END IF;
    IF v_order.payment_status = 'paid' THEN RAISE EXCEPTION 'This order is already paid.'; END IF;
    IF EXISTS (SELECT 1 FROM public.pharmacy_payments WHERE order_id = p_order_id AND status = 'pending') THEN
        RAISE EXCEPTION 'A payment for this order is already awaiting confirmation.';
    END IF;
    INSERT INTO public.pharmacy_payments (order_id, customer_id, amount, payer_name, reference)
    VALUES (p_order_id, v_user, v_order.total_amount, trim(p_payer_name), NULLIF(trim(COALESCE(p_reference, '')), ''))
    RETURNING id INTO v_id;
    RETURN jsonb_build_object('id', v_id, 'status', 'pending');
END;
$$;

CREATE OR REPLACE FUNCTION public.pharmacy_review_payment(
    p_payment_id UUID, p_confirm BOOLEAN, p_note TEXT DEFAULT ''
) RETURNS JSONB
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
    v_user UUID := auth.uid();
    v_pay public.pharmacy_payments%ROWTYPE;
BEGIN
    IF v_user IS NULL OR NOT public.pharmacy_is_team() THEN
        RAISE EXCEPTION 'Only pharmacy staff can review payments.';
    END IF;
    SELECT * INTO v_pay FROM public.pharmacy_payments WHERE id = p_payment_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Payment not found.'; END IF;
    IF v_pay.status <> 'pending' THEN RAISE EXCEPTION 'This payment was already reviewed.'; END IF;

    UPDATE public.pharmacy_payments
    SET status = CASE WHEN p_confirm THEN 'confirmed' ELSE 'rejected' END,
        admin_note = NULLIF(trim(COALESCE(p_note, '')), ''),
        reviewed_by = v_user, reviewed_at = now()
    WHERE id = p_payment_id;

    IF p_confirm THEN
        UPDATE public.pharmacy_orders
        SET payment_status = 'paid',
            status = CASE WHEN status = 'pending' THEN 'confirmed' ELSE status END
        WHERE id = v_pay.order_id;
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        VALUES (v_pay.customer_id, 'Payment confirmed',
                'We received your payment for order #' || left(v_pay.order_id::text, 8) || '. Thank you!');
    ELSE
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        VALUES (v_pay.customer_id, 'Payment not confirmed',
                'We could not confirm your payment for order #' || left(v_pay.order_id::text, 8) || '.'
                || COALESCE(' Reason: ' || NULLIF(trim(COALESCE(p_note, '')), ''), '')
                || ' Please contact support or try again.');
    END IF;
    RETURN jsonb_build_object('id', p_payment_id, 'confirmed', p_confirm);
END;
$$;

CREATE OR REPLACE FUNCTION public.pharmacy_cancel_order(p_order_id UUID)
RETURNS JSONB
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
    v_user UUID := auth.uid();
    v_order public.pharmacy_orders%ROWTYPE;
BEGIN
    IF v_user IS NULL THEN RAISE EXCEPTION 'Authentication required.'; END IF;
    SELECT * INTO v_order FROM public.pharmacy_orders
    WHERE id = p_order_id AND customer_id = v_user FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Order not found.'; END IF;
    IF v_order.status <> 'pending' OR v_order.payment_status <> 'unpaid' THEN
        RAISE EXCEPTION 'Only pending, unpaid orders can be cancelled. Contact support for help.';
    END IF;
    IF EXISTS (SELECT 1 FROM public.pharmacy_payments WHERE order_id = p_order_id AND status IN ('pending', 'confirmed')) THEN
        RAISE EXCEPTION 'This order has a payment awaiting confirmation. Contact support.';
    END IF;
    UPDATE public.pharmacy_orders SET status = 'cancelled' WHERE id = p_order_id;
    RETURN jsonb_build_object('id', p_order_id, 'status', 'cancelled');
END;
$$;

CREATE OR REPLACE FUNCTION public.pharmacy_send_notification(
    p_title TEXT, p_body TEXT, p_user UUID DEFAULT NULL
) RETURNS INTEGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
    v_n INTEGER;
BEGIN
    IF auth.uid() IS NULL OR NOT public.pharmacy_is_team() THEN
        RAISE EXCEPTION 'Only pharmacy staff can send notifications.';
    END IF;
    IF p_title IS NULL OR length(trim(p_title)) < 2 THEN RAISE EXCEPTION 'Enter a title.'; END IF;
    IF p_user IS NULL THEN
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        SELECT id, trim(p_title), trim(COALESCE(p_body, ''))
        FROM public.pharmacy_profiles WHERE role = 'customer';
        GET DIAGNOSTICS v_n = ROW_COUNT;
    ELSE
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        VALUES (p_user, trim(p_title), trim(COALESCE(p_body, '')));
        v_n := 1;
    END IF;
    RETURN v_n;
END;
$$;

REVOKE ALL ON FUNCTION public.pharmacy_submit_payment(UUID, TEXT, TEXT) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.pharmacy_review_payment(UUID, BOOLEAN, TEXT) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.pharmacy_cancel_order(UUID) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.pharmacy_send_notification(TEXT, TEXT, UUID) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.pharmacy_submit_payment(UUID, TEXT, TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION public.pharmacy_review_payment(UUID, BOOLEAN, TEXT) TO authenticated;
GRANT EXECUTE ON FUNCTION public.pharmacy_cancel_order(UUID) TO authenticated;
GRANT EXECUTE ON FUNCTION public.pharmacy_send_notification(TEXT, TEXT, UUID) TO authenticated;

-- ---------------------------------------------------------------- order status trigger
-- Tells the customer when an order changes status and puts stock back when an order is cancelled.
CREATE OR REPLACE FUNCTION public.pharmacy_order_status_changed()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN
        IF NEW.status = 'cancelled' THEN
            UPDATE public.pharmacy_products p
            SET stock_quantity = p.stock_quantity + i.quantity
            FROM public.pharmacy_order_items i
            WHERE i.order_id = NEW.id AND i.product_id = p.id;
        END IF;
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        VALUES (NEW.customer_id, 'Order update',
                'Your order #' || left(NEW.id::text, 8) || ' is now ' || NEW.status || '.');
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.pharmacy_order_status_changed() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS pharmacy_order_status_trg ON public.pharmacy_orders;
CREATE TRIGGER pharmacy_order_status_trg
    AFTER UPDATE OF status ON public.pharmacy_orders
    FOR EACH ROW EXECUTE FUNCTION public.pharmacy_order_status_changed();
