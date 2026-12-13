-- Run ONCE in the Supabase SQL Editor (after 003).
-- Lets admin/pharmacist/staff see every diagnostic booking and update its status,
-- and notifies the customer when the status changes.

GRANT SELECT ON public.pharmacy_diagnostic_bookings TO authenticated;

DROP POLICY IF EXISTS pharmacy_bookings_team_select ON public.pharmacy_diagnostic_bookings;
CREATE POLICY pharmacy_bookings_team_select ON public.pharmacy_diagnostic_bookings
    FOR SELECT TO authenticated
    USING ((SELECT public.pharmacy_is_team()));

-- Staff may change ONLY the status column.
REVOKE UPDATE ON public.pharmacy_diagnostic_bookings FROM authenticated;
GRANT UPDATE (status) ON public.pharmacy_diagnostic_bookings TO authenticated;
DROP POLICY IF EXISTS pharmacy_bookings_team_update ON public.pharmacy_diagnostic_bookings;
CREATE POLICY pharmacy_bookings_team_update ON public.pharmacy_diagnostic_bookings
    FOR UPDATE TO authenticated
    USING ((SELECT public.pharmacy_is_team()))
    WITH CHECK ((SELECT public.pharmacy_is_team()));

-- Tell the customer when their booking changes.
CREATE OR REPLACE FUNCTION public.pharmacy_booking_status_changed()
RETURNS TRIGGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN
        INSERT INTO public.pharmacy_notifications (user_id, title, body)
        VALUES (NEW.customer_id, 'Booking update',
                'Your diagnostic booking for ' || COALESCE(NEW.preferred_date::text, 'your chosen date')
                || ' is now ' || NEW.status || '.');
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.pharmacy_booking_status_changed() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS pharmacy_booking_status_trg ON public.pharmacy_diagnostic_bookings;
CREATE TRIGGER pharmacy_booking_status_trg
    AFTER UPDATE OF status ON public.pharmacy_diagnostic_bookings
    FOR EACH ROW EXECUTE FUNCTION public.pharmacy_booking_status_changed();

-- The app uses these statuses: requested, confirmed, completed, cancelled.
-- Check what your table allows:
--   SELECT pg_get_constraintdef(oid) FROM pg_constraint
--   WHERE conrelid = 'public.pharmacy_diagnostic_bookings'::regclass AND contype = 'c';
