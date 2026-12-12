-- Run ONCE in the existing RescueJah Supabase project's SQL Editor.
-- This is an additive migration; do not rerun schema.sql.

-- Keep the signup trigger aligned with the metadata sent by Pharmacy signup.
CREATE OR REPLACE FUNCTION public.pharmacy_create_profile()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.pharmacy_profiles (id, full_name, phone, role)
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data ->> 'full_name', ''),
        NULLIF(NEW.raw_user_meta_data ->> 'phone', ''),
        'customer'
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.pharmacy_create_order(
    p_items JSONB,
    p_delivery_address TEXT,
    p_notes TEXT DEFAULT ''
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_user UUID := auth.uid();
    v_order_id UUID;
    v_item JSONB;
    v_product public.pharmacy_products%ROWTYPE;
    v_product_id UUID;
    v_qty INTEGER;
    v_total NUMERIC(12,2) := 0;
    v_line_total NUMERIC(12,2);
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;
    IF p_delivery_address IS NULL OR length(trim(p_delivery_address)) < 5 THEN
        RAISE EXCEPTION 'A valid delivery address is required.';
    END IF;
    IF jsonb_typeof(p_items) <> 'array' OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'The cart is empty.';
    END IF;
    IF jsonb_array_length(p_items) > 30 THEN
        RAISE EXCEPTION 'A maximum of 30 different products can be ordered at once.';
    END IF;
    IF EXISTS (
        SELECT 1
        FROM jsonb_array_elements(p_items) AS a(value)
        GROUP BY (a.value->>'product_id')
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'The cart contains a duplicate product. Refresh the cart and try again.';
    END IF;

    -- Lock product rows and validate all requested quantities before writing.
    FOR v_item IN SELECT value FROM jsonb_array_elements(p_items) ORDER BY value->>'product_id'
    LOOP
        v_product_id := (v_item->>'product_id')::UUID;
        v_qty := (v_item->>'quantity')::INTEGER;
        IF v_qty IS NULL OR v_qty < 1 OR v_qty > 100 THEN
            RAISE EXCEPTION 'Invalid product quantity.';
        END IF;
        SELECT * INTO v_product
        FROM public.pharmacy_products
        WHERE id = v_product_id AND is_active = TRUE
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'A selected product is unavailable.';
        END IF;
        IF v_product.requires_prescription THEN
            RAISE EXCEPTION 'This product requires pharmacist prescription approval before checkout.';
        END IF;
        IF v_product.stock_quantity < v_qty THEN
            RAISE EXCEPTION 'Insufficient stock for %.', v_product.name;
        END IF;
        v_total := v_total + (v_product.price * v_qty);
    END LOOP;

    INSERT INTO public.pharmacy_orders (
        customer_id, total_amount, delivery_address, notes, status, payment_status
    ) VALUES (
        v_user, v_total, trim(p_delivery_address), NULLIF(trim(COALESCE(p_notes, '')), ''),
        'pending', 'unpaid'
    ) RETURNING id INTO v_order_id;

    FOR v_item IN SELECT value FROM jsonb_array_elements(p_items) ORDER BY value->>'product_id'
    LOOP
        v_product_id := (v_item->>'product_id')::UUID;
        v_qty := (v_item->>'quantity')::INTEGER;
        SELECT * INTO v_product
        FROM public.pharmacy_products
        WHERE id = v_product_id AND is_active = TRUE
        FOR UPDATE;
        INSERT INTO public.pharmacy_order_items (order_id, product_id, quantity, unit_price)
        VALUES (v_order_id, v_product_id, v_qty, v_product.price);
        UPDATE public.pharmacy_products
        SET stock_quantity = stock_quantity - v_qty
        WHERE id = v_product_id;
    END LOOP;

    RETURN jsonb_build_object(
        'id', v_order_id,
        'total_amount', v_total,
        'status', 'pending',
        'payment_status', 'unpaid'
    );
END;
$$;

REVOKE ALL ON FUNCTION public.pharmacy_create_order(JSONB, TEXT, TEXT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.pharmacy_create_order(JSONB, TEXT, TEXT) FROM anon;
GRANT EXECUTE ON FUNCTION public.pharmacy_create_order(JSONB, TEXT, TEXT) TO authenticated;

-- Limit prescription update privileges to the fields needed for a review.
REVOKE UPDATE ON public.pharmacy_prescriptions FROM authenticated;
GRANT UPDATE (review_status, reviewed_by, review_notes)
ON public.pharmacy_prescriptions TO authenticated;

DROP POLICY IF EXISTS pharmacy_prescriptions_staff_update
ON public.pharmacy_prescriptions;
CREATE POLICY pharmacy_prescriptions_staff_update
ON public.pharmacy_prescriptions
FOR UPDATE TO authenticated
USING ((SELECT public.pharmacy_is_staff()))
WITH CHECK (
    (SELECT public.pharmacy_is_staff())
    AND reviewed_by = (SELECT auth.uid())
    AND review_status IN ('approved', 'rejected')
);
