-- ============================================================================
-- Multi-Event Support Migration
-- Run this in pgAdmin4 Query Tool (copy-paste, then press F5)
--
-- SAFE TO RUN: This only ADDS columns and tables. Nothing is deleted.
-- Your existing data is preserved and backfilled into the new structure.
-- ============================================================================

-- ============================================================================
-- STEP 1: Add event_id to all transactional tables
-- ============================================================================

-- 1a. patients
ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1b. patient_queue
ALTER TABLE patient_queue
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1c. prescriptions
ALTER TABLE prescriptions
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1d. ultrasound_results
ALTER TABLE ultrasound_results
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1e. pharmacy_print_queue
ALTER TABLE pharmacy_print_queue
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1f. medicine_stock_log
ALTER TABLE medicine_stock_log
    ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id);

-- 1g. blood_test_orders (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_orders') THEN
        EXECUTE 'ALTER TABLE blood_test_orders ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id)';
    END IF;
END $$;

-- 1h. blood_test_results (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_results') THEN
        EXECUTE 'ALTER TABLE blood_test_results ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id)';
    END IF;
END $$;

-- 1i. activity_log (if exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'activity_log') THEN
        EXECUTE 'ALTER TABLE activity_log ADD COLUMN IF NOT EXISTS event_id INTEGER REFERENCES event_configuration(config_id)';
    END IF;
END $$;


-- ============================================================================
-- STEP 2: Create junction tables for per-event resources
-- ============================================================================

-- 2a. Event ↔ Doctors (which doctors work at this event)
CREATE TABLE IF NOT EXISTS event_doctors (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES event_configuration(config_id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, doctor_id)
);

-- 2b. Event ↔ Medicines (per-event medicine cabinet with its own stock)
CREATE TABLE IF NOT EXISTS event_medicines (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES event_configuration(config_id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE CASCADE,
    stock_quantity INTEGER DEFAULT 0 CHECK (stock_quantity >= 0),
    reserved_quantity INTEGER DEFAULT 0 CHECK (reserved_quantity >= 0),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, medicine_id)
);

-- 2c. Event ↔ Ultrasound Rooms (which rooms are used at this event)
CREATE TABLE IF NOT EXISTS event_ultrasound_rooms (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES event_configuration(config_id) ON DELETE CASCADE,
    room_id INTEGER NOT NULL REFERENCES ultrasound_rooms(room_id) ON DELETE CASCADE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, room_id)
);

-- 2d. Event ↔ Doctor Tables (which tables are used, with doctor assignment)
CREATE TABLE IF NOT EXISTS event_doctor_tables (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES event_configuration(config_id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES doctor_tables(table_id) ON DELETE CASCADE,
    assigned_doctor_id INTEGER REFERENCES doctors(doctor_id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, table_id)
);

-- 2e. Event ↔ Users (which staff work at this event)
CREATE TABLE IF NOT EXISTS event_users (
    id SERIAL PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES event_configuration(config_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    role_at_event VARCHAR(50),  -- can override user's default role for this event
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, user_id)
);


-- ============================================================================
-- STEP 3: Add indexes for performance
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_patients_event_id ON patients(event_id);
CREATE INDEX IF NOT EXISTS idx_patient_queue_event_id ON patient_queue(event_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_event_id ON prescriptions(event_id);
CREATE INDEX IF NOT EXISTS idx_ultrasound_results_event_id ON ultrasound_results(event_id);
CREATE INDEX IF NOT EXISTS idx_pharmacy_print_queue_event_id ON pharmacy_print_queue(event_id);
CREATE INDEX IF NOT EXISTS idx_medicine_stock_log_event_id ON medicine_stock_log(event_id);

CREATE INDEX IF NOT EXISTS idx_event_doctors_event ON event_doctors(event_id);
CREATE INDEX IF NOT EXISTS idx_event_doctors_doctor ON event_doctors(doctor_id);
CREATE INDEX IF NOT EXISTS idx_event_medicines_event ON event_medicines(event_id);
CREATE INDEX IF NOT EXISTS idx_event_medicines_medicine ON event_medicines(medicine_id);
CREATE INDEX IF NOT EXISTS idx_event_ultrasound_rooms_event ON event_ultrasound_rooms(event_id);
CREATE INDEX IF NOT EXISTS idx_event_doctor_tables_event ON event_doctor_tables(event_id);
CREATE INDEX IF NOT EXISTS idx_event_users_event ON event_users(event_id);
CREATE INDEX IF NOT EXISTS idx_event_users_user ON event_users(user_id);

-- Trigger for event_medicines updated_at
CREATE OR REPLACE TRIGGER update_event_medicines_updated_at
    BEFORE UPDATE ON event_medicines
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();


-- ============================================================================
-- STEP 4: Backfill existing data
-- Link all existing rows to the current active event
-- ============================================================================

DO $$
DECLARE
    active_event_id INTEGER;
BEGIN
    -- Find the active event
    SELECT config_id INTO active_event_id
    FROM event_configuration
    WHERE is_active = TRUE
    LIMIT 1;

    IF active_event_id IS NULL THEN
        RAISE NOTICE 'No active event found. Skipping backfill.';
        RAISE NOTICE 'You can run the backfill later after creating/activating an event.';
        RETURN;
    END IF;

    RAISE NOTICE 'Backfilling data for event ID: %', active_event_id;

    -- 4a. Backfill patients
    UPDATE patients SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4b. Backfill patient_queue
    UPDATE patient_queue SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4c. Backfill prescriptions
    UPDATE prescriptions SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4d. Backfill ultrasound_results
    UPDATE ultrasound_results SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4e. Backfill pharmacy_print_queue
    UPDATE pharmacy_print_queue SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4f. Backfill medicine_stock_log
    UPDATE medicine_stock_log SET event_id = active_event_id WHERE event_id IS NULL;

    -- 4g. Backfill blood_test_orders (if exists)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_orders') THEN
        EXECUTE 'UPDATE blood_test_orders SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;

    -- 4h. Backfill blood_test_results (if exists)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'blood_test_results') THEN
        EXECUTE 'UPDATE blood_test_results SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;

    -- 4i. Backfill activity_log (if exists)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'activity_log') THEN
        EXECUTE 'UPDATE activity_log SET event_id = $1 WHERE event_id IS NULL' USING active_event_id;
    END IF;

    -- ========================================
    -- 4j. Populate junction tables from existing data
    -- ========================================

    -- Copy all active doctors into event_doctors
    INSERT INTO event_doctors (event_id, doctor_id, is_active)
    SELECT active_event_id, doctor_id, is_active
    FROM doctors
    ON CONFLICT (event_id, doctor_id) DO NOTHING;

    -- Copy all medicines with their current stock into event_medicines
    -- Note: reserved_quantity defaults to 0 (medicines table doesn't have this column)
    INSERT INTO event_medicines (event_id, medicine_id, stock_quantity, reserved_quantity, is_active)
    SELECT active_event_id, medicine_id, stock_quantity,
           0,
           CASE WHEN stock_quantity > 0 THEN TRUE ELSE FALSE END
    FROM medicines
    ON CONFLICT (event_id, medicine_id) DO NOTHING;

    -- Copy all active ultrasound rooms into event_ultrasound_rooms
    INSERT INTO event_ultrasound_rooms (event_id, room_id, is_active)
    SELECT active_event_id, room_id, is_active
    FROM ultrasound_rooms
    ON CONFLICT (event_id, room_id) DO NOTHING;

    -- Copy all doctor tables into event_doctor_tables
    INSERT INTO event_doctor_tables (event_id, table_id, assigned_doctor_id, is_active)
    SELECT active_event_id, table_id, assigned_doctor_id, is_active
    FROM doctor_tables
    ON CONFLICT (event_id, table_id) DO NOTHING;

    -- Copy all users into event_users
    INSERT INTO event_users (event_id, user_id, role_at_event, is_active)
    SELECT active_event_id, user_id, role, is_active
    FROM users
    ON CONFLICT (event_id, user_id) DO NOTHING;

    RAISE NOTICE 'Backfill completed successfully!';
END $$;


-- ============================================================================
-- STEP 5: Add status field to event_configuration for lifecycle
-- ============================================================================

ALTER TABLE event_configuration
    ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'Draft'
    CHECK (status IN ('Draft', 'Setup', 'Active', 'Completed', 'Cancelled'));

-- Update existing active events
UPDATE event_configuration SET status = 'Active' WHERE is_active = TRUE AND status = 'Draft';
UPDATE event_configuration SET status = 'Completed' WHERE is_active = FALSE AND status = 'Draft';


-- ============================================================================
-- DONE!
-- ============================================================================

DO $$
DECLARE
    event_count INTEGER;
    junction_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO event_count FROM event_configuration;
    SELECT COUNT(*) INTO junction_count FROM event_doctors;

    RAISE NOTICE '==========================================';
    RAISE NOTICE 'Multi-Event Migration Complete!';
    RAISE NOTICE '==========================================';
    RAISE NOTICE 'Events: %', event_count;
    RAISE NOTICE 'Event-Doctor links: %', junction_count;
    RAISE NOTICE '';
    RAISE NOTICE 'New tables created:';
    RAISE NOTICE '  - event_doctors (event <-> doctors)';
    RAISE NOTICE '  - event_medicines (event <-> medicines with stock)';
    RAISE NOTICE '  - event_ultrasound_rooms (event <-> rooms)';
    RAISE NOTICE '  - event_doctor_tables (event <-> tables)';
    RAISE NOTICE '  - event_users (event <-> staff)';
    RAISE NOTICE '';
    RAISE NOTICE 'New columns added:';
    RAISE NOTICE '  - event_id on patients, patient_queue, prescriptions,';
    RAISE NOTICE '    ultrasound_results, pharmacy_print_queue, medicine_stock_log,';
    RAISE NOTICE '    blood_test_orders, blood_test_results, activity_log';
    RAISE NOTICE '==========================================';
END $$;
