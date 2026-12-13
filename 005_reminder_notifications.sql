-- Run ONCE in the Supabase SQL Editor (after 003).
-- Makes reminders reach customers even when the app is closed: at the reminder time a
-- notification appears in their bell. (While the app is open they also get a pop-up alert.)

ALTER TABLE public.pharmacy_reminders ADD COLUMN IF NOT EXISTS timezone TEXT NOT NULL DEFAULT 'Africa/Lagos';
ALTER TABLE public.pharmacy_reminders ADD COLUMN IF NOT EXISTS last_fired_on DATE;

CREATE OR REPLACE FUNCTION public.pharmacy_fire_reminders()
RETURNS INTEGER
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $$
DECLARE
    v_n INTEGER;
BEGIN
    WITH due AS (
        UPDATE public.pharmacy_reminders r
        SET last_fired_on = (now() AT TIME ZONE r.timezone)::date
        WHERE r.is_active
          AND r.last_fired_on IS DISTINCT FROM (now() AT TIME ZONE r.timezone)::date
          AND r.remind_time <= (now() AT TIME ZONE r.timezone)::time
          AND r.remind_time >  (now() AT TIME ZONE r.timezone)::time - interval '10 minutes'
          AND r.created_at <= now() - interval '1 minute'
        RETURNING r.user_id, r.title, r.note
    )
    INSERT INTO public.pharmacy_notifications (user_id, title, body)
    SELECT user_id, 'Reminder: ' || title, COALESCE(NULLIF(note, ''), 'It is time for your reminder.')
    FROM due;
    GET DIAGNOSTICS v_n = ROW_COUNT;
    RETURN v_n;
END;
$$;
REVOKE ALL ON FUNCTION public.pharmacy_fire_reminders() FROM PUBLIC, anon, authenticated;

-- ------------------------------------------------------------------
-- Schedule it every minute. pg_cron must be enabled first:
--   Supabase dashboard -> Database -> Extensions -> search "pg_cron" -> enable.
-- Then run this (separately):
--
--   SELECT cron.schedule('pharmacy-reminders', '* * * * *', $$SELECT public.pharmacy_fire_reminders();$$);
--
-- To stop it later:   SELECT cron.unschedule('pharmacy-reminders');
-- To test right now:  SELECT public.pharmacy_fire_reminders();
