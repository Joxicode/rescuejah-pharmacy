
-- =========================================================
-- RESCUEJAH PHARMACY: SECURE CHECKOUT MIGRATION
-- Run once in the existing Supabase project.
-- Additive migration. Does not modify Savings tables.
-- =========================================================

-- 1. Keep Pharmacy signup profiles synchronized.
CREATE OR REPLACE FUNCTION public.pharmacy_create_profile()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.pharmacy_profiles
        (id, full_name, phone, role)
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


-- 2. Track whether reserved stock has been released.
ALTER TABLE public.pharmacy_orders
ADD COLUMN IF NOT EXISTS stock_released BOOLEAN
NOT NULL DEFAULT FALSE;


-- 3. Restore reserved stock when an order is cancelled
--    or payment is marked failed.
CREATE OR REPLACE FUNCTION public.pharmacy_release_order_stock()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_item RECORD;
BEGIN
    IF OLD.stock_released = FALSE
       AND (
           NEW.status = 'cancelled'
           OR NEW.payment_status = 'failed'
       )
    THEN
        FOR v_item IN
            SELECT product_id, quantity
            FROM public.pharmacy_order_items
            WHERE order_id = NEW.id
        LOOP
            UPDATE public.pharmacy_products
            SET stock_quantity = stock_quantity + v_item.quantity
            WHERE id = v_item.product_id;
        END LOOP;

        NEW.stock_released := TRUE;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS pharmacy_release_stock_trigger
ON public.pharmacy_orders;

CREATE TRIGGER pharmacy_release_stock_trigger
BEFORE UPDATE OF status, payment_status
ON public.pharmacy_orders
FOR EACH ROW
EXECUTE FUNCTION public.pharmacy_release_order_stock();


-- 4. Secure and atomic order creation.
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
    v_count INTEGER := 0;
BEGIN
    IF v_user IS NULL THEN
        RAISE EXCEPTION 'Authentication required.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.pharmacy_profiles
        WHERE id = v_user
    ) THEN
        RAISE EXCEPTION 'Pharmacy profile not found.';
    END IF;

    IF p_delivery_address IS NULL
       OR length(trim(p_delivery_address)) < 5
    THEN
        RAISE EXCEPTION 'A valid delivery address is required.';
    END IF;

    IF p_items IS NULL
       OR jsonb_typeof(p_items) <> 'array'
       OR jsonb_array_length(p_items) = 0
    THEN
        RAISE EXCEPTION 'Your cart is empty.';
    END IF;

    IF jsonb_array_length(p_items) > 30 THEN
        RAISE EXCEPTION
            'A maximum of 30 different products can be ordered.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM jsonb_array_elements(p_items) AS item(value)
        WHERE jsonb_typeof(item.value) <> 'object'
           OR item.value ->> 'product_id' IS NULL
           OR item.value ->> 'quantity' IS NULL
    ) THEN
        RAISE EXCEPTION 'Invalid cart item.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM jsonb_array_elements(p_items) AS item(value)
        GROUP BY item.value ->> 'product_id'
        HAVING COUNT(*) > 1
    ) THEN
        RAISE EXCEPTION 'Duplicate products found in your cart.';
    END IF;

    -- Validate all products and reserve stock.
    -- Consistent product locking order reduces deadlock risk.
    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
        ORDER BY value ->> 'product_id'
    LOOP
        BEGIN
            v_product_id := (v_item ->> 'product_id')::UUID;
            v_qty := (v_item ->> 'quantity')::INTEGER;
        EXCEPTION
            WHEN OTHERS THEN
                RAISE EXCEPTION 'Invalid product ID or quantity.';
        END;

        IF v_qty IS NULL OR v_qty < 1 OR v_qty > 100 THEN
            RAISE EXCEPTION 'Quantity must be between 1 and 100.';
        END IF;

        SELECT *
        INTO v_product
        FROM public.pharmacy_products
        WHERE id = v_product_id
          AND is_active = TRUE
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'A selected product is unavailable.';
        END IF;

        IF v_product.requires_prescription THEN
            RAISE EXCEPTION
                'This medicine requires pharmacist approval before checkout.';
        END IF;

        IF v_product.stock_quantity < v_qty THEN
            RAISE EXCEPTION
                'Insufficient stock for %.', v_product.name;
        END IF;

        v_total := v_total + (v_product.price * v_qty);
        v_count := v_count + 1;
    END LOOP;

    IF v_count = 0 THEN
        RAISE EXCEPTION 'Your cart is empty.';
    END IF;

    -- Create the unpaid order.
    INSERT INTO public.pharmacy_orders (
        customer_id,
        total_amount,
        delivery_address,
        notes,
        status,
        payment_status,
        stock_released
    )
    VALUES (
        v_user,
        v_total,
        trim(p_delivery_address),
        NULLIF(trim(COALESCE(p_notes, '')), ''),
        'pending',
        'unpaid',
        FALSE
    )
    RETURNING id INTO v_order_id;

    -- Create order items and deduct reserved stock.
    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
        ORDER BY value ->> 'product_id'
    LOOP
        v_product_id := (v_item ->> 'product_id')::UUID;
        v_qty := (v_item ->> 'quantity')::INTEGER;

        SELECT *
        INTO v_product
        FROM public.pharmacy_products
        WHERE id = v_product_id
        FOR UPDATE;

        INSERT INTO public.pharmacy_order_items (
            order_id,
            product_id,
            quantity,
            unit_price
        )
        VALUES (
            v_order_id,
            v_product_id,
            v_qty,
            v_product.price
        );

        UPDATE public.pharmacy_products
        SET stock_quantity = stock_quantity - v_qty
        WHERE id = v_product_id;
    END LOOP;

    RETURN jsonb_build_object(
        'id', v_order_id,
        'total_amount', v_total,
        'status', 'pending',
        'payment_status', 'unpaid',
        'stock_reserved', TRUE
    );
END;
$$;


-- 5. Restrict access to the checkout function.
REVOKE ALL ON FUNCTION
    public.pharmacy_create_order(JSONB, TEXT, TEXT)
FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION
    public.pharmacy_create_order(JSONB, TEXT, TEXT)
TO authenticated;


-- 6. Restrict prescription review privileges.
REVOKE UPDATE ON public.pharmacy_prescriptions
FROM authenticated;

GRANT UPDATE (
    review_status,
    reviewed_by,
    review_notes
)
ON public.pharmacy_prescriptions
TO authenticated;


-- 7. Replace the prescription review policy.
DROP POLICY IF EXISTS pharmacy_prescriptions_staff_update
ON public.pharmacy_prescriptions;

CREATE POLICY pharmacy_prescriptions_staff_update
ON public.pharmacy_prescriptions
FOR UPDATE TO authenticated
USING (
    (SELECT public.pharmacy_is_staff())
    AND review_status = 'pending'
)
WITH CHECK (
    (SELECT public.pharmacy_is_staff())
    AND reviewed_by = (SELECT auth.uid())
    AND review_status IN ('approved', 'rejected')
);


-- =========================================================
-- END OF MIGRATION
-- =========================================================
