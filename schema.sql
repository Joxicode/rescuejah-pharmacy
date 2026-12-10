
-- =========================================================
-- RESCUEJAH PHARMACY DATABASE
-- Shared Supabase Project
-- Independent from Django RescueJah Savings
-- =========================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- =========================================================
-- 1. PHARMACY PROFILES
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL DEFAULT '',
    phone TEXT,
    role TEXT NOT NULL DEFAULT 'customer'
        CHECK (role IN ('customer', 'pharmacist', 'staff', 'admin')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- 2. PHARMACY CATEGORIES
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- 3. PHARMACY PRODUCTS
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_products (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id UUID REFERENCES public.pharmacy_categories(id)
        ON DELETE SET NULL,
    name TEXT NOT NULL,
    description TEXT,
    sku TEXT UNIQUE,
    price NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    stock_quantity INTEGER NOT NULL DEFAULT 0
        CHECK (stock_quantity >= 0),
    requires_prescription BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- 4. PHARMACY ORDERS
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL
        REFERENCES public.pharmacy_profiles(id),
    total_amount NUMERIC(12,2) NOT NULL DEFAULT 0
        CHECK (total_amount >= 0),
    delivery_address TEXT NOT NULL,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN (
            'pending', 'confirmed', 'processing',
            'ready', 'shipped', 'delivered', 'cancelled'
        )),
    payment_status TEXT NOT NULL DEFAULT 'unpaid'
        CHECK (payment_status IN (
            'unpaid', 'pending', 'paid', 'failed', 'refunded'
        )),
    payment_reference TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- 5. PHARMACY ORDER ITEMS
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL
        REFERENCES public.pharmacy_orders(id) ON DELETE CASCADE,
    product_id UUID NOT NULL
        REFERENCES public.pharmacy_products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0)
);

-- =========================================================
-- 6. PHARMACY PRESCRIPTIONS
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL
        REFERENCES public.pharmacy_profiles(id),
    private_object_path TEXT NOT NULL,
    review_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (review_status IN (
            'pending', 'approved', 'rejected'
        )),
    reviewed_by UUID REFERENCES public.pharmacy_profiles(id),
    review_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- 7. PHARMACY DIAGNOSTIC SERVICES
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_diagnostic_services (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    description TEXT,
    price NUMERIC(12,2) NOT NULL DEFAULT 0
        CHECK (price >= 0),
    provider_type TEXT NOT NULL DEFAULT 'partner',
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- =========================================================
-- 8. PHARMACY DIAGNOSTIC BOOKINGS
-- =========================================================

CREATE TABLE IF NOT EXISTS public.pharmacy_diagnostic_bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID NOT NULL
        REFERENCES public.pharmacy_profiles(id),
    service_id UUID NOT NULL
        REFERENCES public.pharmacy_diagnostic_services(id),
    preferred_date DATE NOT NULL,
    location TEXT NOT NULL,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'requested'
        CHECK (status IN (
            'requested', 'confirmed', 'completed', 'cancelled'
        )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================================
-- INDEXES
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_pharmacy_products_category
ON public.pharmacy_products(category_id);

CREATE INDEX IF NOT EXISTS idx_pharmacy_products_active
ON public.pharmacy_products(is_active);

CREATE INDEX IF NOT EXISTS idx_pharmacy_orders_customer
ON public.pharmacy_orders(customer_id);

CREATE INDEX IF NOT EXISTS idx_pharmacy_orders_status
ON public.pharmacy_orders(status);

CREATE INDEX IF NOT EXISTS idx_pharmacy_order_items_order
ON public.pharmacy_order_items(order_id);

CREATE INDEX IF NOT EXISTS idx_pharmacy_prescriptions_customer
ON public.pharmacy_prescriptions(customer_id);

CREATE INDEX IF NOT EXISTS idx_pharmacy_bookings_customer
ON public.pharmacy_diagnostic_bookings(customer_id);


-- =========================================================
-- AUTHENTICATION PROFILE AUTOMATION
-- =========================================================

CREATE OR REPLACE FUNCTION public.pharmacy_create_profile()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.pharmacy_profiles (
        id, full_name, role
    )
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data ->> 'full_name', ''),
        'customer'
    )
    ON CONFLICT (id) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS pharmacy_auth_user_created
ON auth.users;

CREATE TRIGGER pharmacy_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW
EXECUTE FUNCTION public.pharmacy_create_profile();

-- Backfill any existing Auth users without profiles.
INSERT INTO public.pharmacy_profiles (id, full_name, role)
SELECT
    id,
    COALESCE(raw_user_meta_data ->> 'full_name', ''),
    'customer'
FROM auth.users
ON CONFLICT (id) DO NOTHING;


-- =========================================================
-- STAFF ROLE CHECK FUNCTIONS
-- =========================================================

CREATE OR REPLACE FUNCTION public.pharmacy_is_staff()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.pharmacy_profiles
        WHERE id = (SELECT auth.uid())
        AND role IN ('pharmacist', 'staff', 'admin')
    );
$$;

CREATE OR REPLACE FUNCTION public.pharmacy_is_admin()
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.pharmacy_profiles
        WHERE id = (SELECT auth.uid())
        AND role = 'admin'
    );
$$;

GRANT EXECUTE ON FUNCTION public.pharmacy_is_staff()
TO authenticated;

GRANT EXECUTE ON FUNCTION public.pharmacy_is_admin()
TO authenticated;


-- =========================================================
-- ENABLE ROW LEVEL SECURITY
-- =========================================================

ALTER TABLE public.pharmacy_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_prescriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_diagnostic_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pharmacy_diagnostic_bookings ENABLE ROW LEVEL SECURITY;


-- =========================================================
-- REMOVE PREVIOUS PHARMACY POLICIES
-- Makes this policy section safe to rerun.
-- =========================================================

DO $$
DECLARE
    p RECORD;
BEGIN
    FOR p IN
        SELECT schemaname, tablename, policyname
        FROM pg_policies
        WHERE schemaname = 'public'
        AND tablename LIKE 'pharmacy_%'
    LOOP
        EXECUTE format(
            'DROP POLICY IF EXISTS %I ON %I.%I',
            p.policyname, p.schemaname, p.tablename
        );
    END LOOP;
END;
$$;


-- =========================================================
-- PROFILE POLICIES
-- =========================================================

CREATE POLICY pharmacy_profiles_read
ON public.pharmacy_profiles
FOR SELECT TO authenticated
USING (
    id = (SELECT auth.uid())
    OR (SELECT public.pharmacy_is_staff())
);

CREATE POLICY pharmacy_profiles_update
ON public.pharmacy_profiles
FOR UPDATE TO authenticated
USING (
    id = (SELECT auth.uid())
)
WITH CHECK (
    id = (SELECT auth.uid())
    AND role = 'customer'
);


-- =========================================================
-- CATALOGUE POLICIES
-- =========================================================

CREATE POLICY pharmacy_categories_read
ON public.pharmacy_categories
FOR SELECT TO anon, authenticated
USING (true);

CREATE POLICY pharmacy_categories_admin
ON public.pharmacy_categories
FOR ALL TO authenticated
USING ((SELECT public.pharmacy_is_admin()))
WITH CHECK ((SELECT public.pharmacy_is_admin()));

CREATE POLICY pharmacy_products_read
ON public.pharmacy_products
FOR SELECT TO anon, authenticated
USING (is_active = true);

CREATE POLICY pharmacy_products_admin
ON public.pharmacy_products
FOR ALL TO authenticated
USING ((SELECT public.pharmacy_is_admin()))
WITH CHECK ((SELECT public.pharmacy_is_admin()));

CREATE POLICY pharmacy_diagnostics_read
ON public.pharmacy_diagnostic_services
FOR SELECT TO anon, authenticated
USING (is_active = true);

CREATE POLICY pharmacy_diagnostics_admin
ON public.pharmacy_diagnostic_services
FOR ALL TO authenticated
USING ((SELECT public.pharmacy_is_admin()))
WITH CHECK ((SELECT public.pharmacy_is_admin()));


-- =========================================================
-- ORDER POLICIES
-- =========================================================

CREATE POLICY pharmacy_orders_read
ON public.pharmacy_orders
FOR SELECT TO authenticated
USING (
    customer_id = (SELECT auth.uid())
    OR (SELECT public.pharmacy_is_staff())
);

CREATE POLICY pharmacy_order_items_read
ON public.pharmacy_order_items
FOR SELECT TO authenticated
USING (
    EXISTS (
        SELECT 1
        FROM public.pharmacy_orders o
        WHERE o.id = order_id
        AND (
            o.customer_id = (SELECT auth.uid())
            OR (SELECT public.pharmacy_is_staff())
        )
    )
);


-- =========================================================
-- PRESCRIPTION POLICIES
-- =========================================================

CREATE POLICY pharmacy_prescriptions_read
ON public.pharmacy_prescriptions
FOR SELECT TO authenticated
USING (
    customer_id = (SELECT auth.uid())
    OR (SELECT public.pharmacy_is_staff())
);

CREATE POLICY pharmacy_prescriptions_insert
ON public.pharmacy_prescriptions
FOR INSERT TO authenticated
WITH CHECK (
    customer_id = (SELECT auth.uid())
    AND review_status = 'pending'
    AND reviewed_by IS NULL
    AND review_notes IS NULL
);


-- Only pharmacy staff can update prescription reviews.
CREATE POLICY pharmacy_prescriptions_staff_update
ON public.pharmacy_prescriptions
FOR UPDATE TO authenticated
USING ((SELECT public.pharmacy_is_staff()))
WITH CHECK ((SELECT public.pharmacy_is_staff()));


-- =========================================================
-- DIAGNOSTIC BOOKING POLICIES
-- =========================================================

CREATE POLICY pharmacy_bookings_read
ON public.pharmacy_diagnostic_bookings
FOR SELECT TO authenticated
USING (
    customer_id = (SELECT auth.uid())
    OR (SELECT public.pharmacy_is_staff())
);

CREATE POLICY pharmacy_bookings_insert
ON public.pharmacy_diagnostic_bookings
FOR INSERT TO authenticated
WITH CHECK (
    customer_id = (SELECT auth.uid())
    AND status = 'requested'
);


-- =========================================================
-- TABLE PERMISSIONS
-- =========================================================

GRANT USAGE ON SCHEMA public TO anon, authenticated;

GRANT SELECT ON
    public.pharmacy_categories,
    public.pharmacy_products,
    public.pharmacy_diagnostic_services
TO anon, authenticated;

GRANT SELECT ON
    public.pharmacy_profiles,
    public.pharmacy_orders,
    public.pharmacy_order_items,
    public.pharmacy_prescriptions,
    public.pharmacy_diagnostic_bookings
TO authenticated;

GRANT UPDATE (full_name, phone)
ON public.pharmacy_profiles
TO authenticated;

GRANT INSERT (
    customer_id,
    private_object_path
)
ON public.pharmacy_prescriptions
TO authenticated;

GRANT INSERT (
    customer_id,
    service_id,
    preferred_date,
    location,
    notes
)
ON public.pharmacy_diagnostic_bookings
TO authenticated;

GRANT INSERT, UPDATE, DELETE
ON public.pharmacy_categories,
   public.pharmacy_products,
   public.pharmacy_diagnostic_services
TO authenticated;

GRANT UPDATE
ON public.pharmacy_prescriptions,
   public.pharmacy_diagnostic_bookings
TO authenticated;


-- =========================================================
-- PRIVATE PRESCRIPTION STORAGE
-- =========================================================

INSERT INTO storage.buckets (
    id, name, public
)
VALUES (
    'pharmacy-prescriptions',
    'pharmacy-prescriptions',
    false
)
ON CONFLICT (id) DO UPDATE
SET public = false;


-- Customers can upload only into their own UUID folder.
CREATE POLICY pharmacy_prescription_upload
ON storage.objects
FOR INSERT TO authenticated
WITH CHECK (
    bucket_id = 'pharmacy-prescriptions'
    AND (storage.foldername(name))[1] = (SELECT auth.uid())::text
);

-- Customers can view their own documents.
CREATE POLICY pharmacy_prescription_read
ON storage.objects
FOR SELECT TO authenticated
USING (
    bucket_id = 'pharmacy-prescriptions'
    AND (
        (storage.foldername(name))[1] = (SELECT auth.uid())::text
        OR (SELECT public.pharmacy_is_staff())
    )
);


-- =========================================================
-- END OF RESCUEJAH PHARMACY SCHEMA
-- =========================================================
