-- Run ONCE in the Supabase SQL Editor (after 001). Additive: it only adds
-- policies/grants so admin & staff accounts can manage products and orders.
-- Policies are permissive and OR-ed with your existing ones.

CREATE OR REPLACE FUNCTION public.pharmacy_is_admin()
RETURNS BOOLEAN
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.pharmacy_profiles
        WHERE id = (SELECT auth.uid()) AND role = 'admin'
    );
$$;
REVOKE ALL ON FUNCTION public.pharmacy_is_admin() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.pharmacy_is_admin() TO authenticated;

-- Products: admins can see everything (incl. inactive), add and edit.
GRANT SELECT, INSERT, UPDATE ON public.pharmacy_products TO authenticated;
DROP POLICY IF EXISTS pharmacy_products_admin_select ON public.pharmacy_products;
CREATE POLICY pharmacy_products_admin_select ON public.pharmacy_products
    FOR SELECT TO authenticated USING ((SELECT public.pharmacy_is_admin()));
DROP POLICY IF EXISTS pharmacy_products_admin_insert ON public.pharmacy_products;
CREATE POLICY pharmacy_products_admin_insert ON public.pharmacy_products
    FOR INSERT TO authenticated WITH CHECK ((SELECT public.pharmacy_is_admin()));
DROP POLICY IF EXISTS pharmacy_products_admin_update ON public.pharmacy_products;
CREATE POLICY pharmacy_products_admin_update ON public.pharmacy_products
    FOR UPDATE TO authenticated
    USING ((SELECT public.pharmacy_is_admin()))
    WITH CHECK ((SELECT public.pharmacy_is_admin()));

-- Orders: staff/admin can read all orders and change ONLY the status column.
-- (payment_status stays untouchable from the app until Paystack verification exists.)
DROP POLICY IF EXISTS pharmacy_orders_staff_select ON public.pharmacy_orders;
CREATE POLICY pharmacy_orders_staff_select ON public.pharmacy_orders
    FOR SELECT TO authenticated
    USING ((SELECT public.pharmacy_is_staff()) OR (SELECT public.pharmacy_is_admin()));
REVOKE UPDATE ON public.pharmacy_orders FROM authenticated;
GRANT UPDATE (status) ON public.pharmacy_orders TO authenticated;
DROP POLICY IF EXISTS pharmacy_orders_staff_update ON public.pharmacy_orders;
CREATE POLICY pharmacy_orders_staff_update ON public.pharmacy_orders
    FOR UPDATE TO authenticated
    USING ((SELECT public.pharmacy_is_staff()) OR (SELECT public.pharmacy_is_admin()))
    WITH CHECK ((SELECT public.pharmacy_is_staff()) OR (SELECT public.pharmacy_is_admin()));

DROP POLICY IF EXISTS pharmacy_order_items_staff_select ON public.pharmacy_order_items;
CREATE POLICY pharmacy_order_items_staff_select ON public.pharmacy_order_items
    FOR SELECT TO authenticated
    USING ((SELECT public.pharmacy_is_staff()) OR (SELECT public.pharmacy_is_admin()));

-- Let staff/admin see customer names and phones on orders and prescriptions.
DROP POLICY IF EXISTS pharmacy_profiles_staff_select ON public.pharmacy_profiles;
CREATE POLICY pharmacy_profiles_staff_select ON public.pharmacy_profiles
    FOR SELECT TO authenticated
    USING ((SELECT public.pharmacy_is_staff()) OR (SELECT public.pharmacy_is_admin()));

-- Check which order statuses your table allows (the app uses:
-- pending, confirmed, dispatched, delivered, cancelled):
--   SELECT pg_get_constraintdef(oid) FROM pg_constraint
--   WHERE conrelid = 'public.pharmacy_orders'::regclass AND contype = 'c';

-- Make yourself admin (replace the email, run separately):
--   UPDATE public.pharmacy_profiles SET role = 'admin'
--   WHERE id = (SELECT id FROM auth.users WHERE email = 'YOUR_EMAIL_HERE');
