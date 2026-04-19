-- ============================================================
-- Migration: Performance indexes, unique constraints, and fixes
-- Run this against your existing database ONCE.
-- ============================================================

-- ----------------------------------------------------------------
-- 1. Unique constraint on patient_queue
--    Prevents two 'Waiting' or 'In Progress' entries for the same
--    patient in the same queue type within the same event.
-- ----------------------------------------------------------------
CREATE UNIQUE INDEX IF NOT EXISTS idx_patient_queue_no_duplicate_active
    ON patient_queue (patient_id, queue_type, event_id)
    WHERE status IN ('Waiting', 'In Progress');

-- ----------------------------------------------------------------
-- 2. Unique constraint on patients (national_id per event)
--    Prevents the race condition where two receptionists register
--    the same patient simultaneously.
-- ----------------------------------------------------------------
ALTER TABLE patients
    DROP CONSTRAINT IF EXISTS patients_national_id_event_unique;

ALTER TABLE patients
    ADD CONSTRAINT patients_national_id_event_unique
    UNIQUE (national_id, event_id);

-- ----------------------------------------------------------------
-- 3. Performance indexes for queue operations
--    Critical for 100-500 patients/day throughput.
-- ----------------------------------------------------------------

-- Fast lookup of active queues by event+status+type
CREATE INDEX IF NOT EXISTS idx_patient_queue_event_status_type
    ON patient_queue (event_id, status, queue_type)
    WHERE status != 'Completed';

-- Fast lookup of patients by event + status
CREATE INDEX IF NOT EXISTS idx_patients_event_status
    ON patients (event_id, current_status, created_at DESC);

-- Fast pharmacy queue polling
CREATE INDEX IF NOT EXISTS idx_pharmacy_print_queue_event_status
    ON pharmacy_print_queue (event_id, status, created_at DESC);

-- Fast prescription lookup by patient+event
CREATE INDEX IF NOT EXISTS idx_prescriptions_patient_event
    ON prescriptions (patient_id, event_id, created_at DESC);

-- Fast blood test queue lookup
CREATE INDEX IF NOT EXISTS idx_patient_queue_blood_test
    ON patient_queue (event_id, queue_type, status)
    WHERE queue_type = 'Blood Test';

-- ----------------------------------------------------------------
-- 4. Ensure patient_queue supports Blood Test queue_type
--    The original schema only allowed 'Doctor' and 'Ultrasound'.
-- ----------------------------------------------------------------
ALTER TABLE patient_queue
    DROP CONSTRAINT IF EXISTS patient_queue_queue_type_check;

ALTER TABLE patient_queue
    ADD CONSTRAINT patient_queue_queue_type_check
    CHECK (queue_type IN ('Doctor', 'Ultrasound', 'Blood Test'));

-- ----------------------------------------------------------------
-- 5. Ensure patients.current_status supports Blood Test status
-- ----------------------------------------------------------------
ALTER TABLE patients
    DROP CONSTRAINT IF EXISTS patients_current_status_check;

ALTER TABLE patients
    ADD CONSTRAINT patients_current_status_check
    CHECK (current_status IN (
        'Registered',
        'In Ultrasound Queue', 'In Ultrasound',
        'In Doctor Queue', 'With Doctor',
        'In Blood Test Queue', 'Blood Test In Progress',
        'In Pharmacy Queue',
        'Completed'
    ));
