-- ============================================================================
-- Fix: Re-run backfill after reserved_quantity error
-- Run this in pgAdmin4 if the main migration failed at the backfill step.
-- Safe to run multiple times (uses ON CONFLICT DO NOTHING).
-- ============================================================================

DO $$
DECLARE
    active_event_id INTEGER;
BEGIN
    SELECT config_id INTO active_event_id
    FROM event_configuration
    WHERE is_active = TRUE
    LIMIT 1;

    IF active_event_id IS NULL THEN
        RAISE NOTICE 'No active event found. Skipping backfill.';
        RETURN;
    END IF;

    RAISE NOTICE 'Backfilling data for event ID: %', active_event_id;

    -- Backfill transactional tables
    UPDATE patients SET event_id = active_event_id WHERE event_id IS NULL;
    UPDATE patient_queue SET event_id = active_event_id WHERE event_id IS NULL;
    UPDATE prescriptions SET event_id = active_event_id WHERE event_id IS NULL;
    UPDATE ultrasound_results SET event_id = active_event_id WHERE event_id IS NULL;
    UPDATE pharmacy_print_queue SET event_id = active_event_id WHERE event_id IS NULL;
    UPDATE medicine_stock_log SET event_id = active_event_id WHERE event_id IS NULL;

    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_orders') THEN
        EXECUTE 'UPDATE blood_test_orders SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_results') THEN
        EXECUTE 'UPDATE blood_test_results SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'activity_log') THEN
        EXECUTE 'UPDATE activity_log SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;

    -- Populate junction tables
    INSERT INTO event_doctors (event_id, doctor_id, is_active)
    SELECT active_event_id, doctor_id, is_active
    FROM doctors
    ON CONFLICT (event_id, doctor_id) DO NOTHING;

    -- FIX: Use 0 for reserved_quantity (medicines table doesn't have this column)
    INSERT INTO event_medicines (event_id, medicine_id, stock_quantity, reserved_quantity, is_active)
    SELECT active_event_id, medicine_id, stock_quantity, 0,
           CASE WHEN stock_quantity > 0 THEN TRUE ELSE FALSE END
    FROM medicines
    ON CONFLICT (event_id, medicine_id) DO NOTHING;

    INSERT INTO event_ultrasound_rooms (event_id, room_id, is_active)
    SELECT active_event_id, room_id, is_active
    FROM ultrasound_rooms
    ON CONFLICT (event_id, room_id) DO NOTHING;

    INSERT INTO event_doctor_tables (event_id, table_id, assigned_doctor_id, is_active)
    SELECT active_event_id, table_id, assigned_doctor_id, is_active
    FROM doctor_tables
    ON CONFLICT (event_id, table_id) DO NOTHING;

    INSERT INTO event_users (event_id, user_id, role_at_event, is_active)
    SELECT active_event_id, user_id, role, is_active
    FROM users
    ON CONFLICT (event_id, user_id) DO NOTHING;

    RAISE NOTICE 'Backfill completed successfully!';
END $$;

-- Also ensure status column exists and is set
ALTER TABLE event_configuration
    ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'Draft'
    CHECK (status IN ('Draft', 'Setup', 'Active', 'Completed', 'Cancelled'));

UPDATE event_configuration SET status = 'Active' WHERE is_active = TRUE AND status = 'Draft';
UPDATE event_configuration SET status = 'Completed' WHERE is_active = FALSE AND status = 'Draft';

-- Verify
SELECT 'event_doctors' as table_name, COUNT(*) as rows FROM event_doctors
UNION ALL SELECT 'event_medicines', COUNT(*) FROM event_medicines
UNION ALL SELECT 'event_ultrasound_rooms', COUNT(*) FROM event_ultrasound_rooms
UNION ALL SELECT 'event_doctor_tables', COUNT(*) FROM event_doctor_tables
UNION ALL SELECT 'event_users', COUNT(*) FROM event_users;
