-- Migration: Master Patients Table
-- Creates a global patient registry keyed by national_id.
-- The existing `patients` table becomes event-scoped, linking to master_patients.
--
-- Before: patients has national_id UNIQUE, one row per person ever
-- After:  master_patients has national_id UNIQUE, patients has one row per person per event

-- 1. Create master_patients table
CREATE TABLE IF NOT EXISTS master_patients (
    master_patient_id SERIAL PRIMARY KEY,
    national_id VARCHAR(50) UNIQUE NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE NOT NULL,
    age INTEGER NOT NULL,
    gender VARCHAR(20) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    phone_number VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Backfill master_patients from existing patients data
INSERT INTO master_patients (national_id, first_name, last_name, date_of_birth, age, gender, phone_number, created_at)
SELECT DISTINCT ON (national_id)
    national_id, first_name, last_name, date_of_birth, age, gender, phone_number, created_at
FROM patients
WHERE national_id IS NOT NULL
ORDER BY national_id, created_at ASC
ON CONFLICT (national_id) DO NOTHING;

-- 3. Add master_patient_id column to patients table
ALTER TABLE patients
    ADD COLUMN IF NOT EXISTS master_patient_id INTEGER REFERENCES master_patients(master_patient_id);

-- 4. Backfill master_patient_id in existing patients rows
UPDATE patients p
SET master_patient_id = mp.master_patient_id
FROM master_patients mp
WHERE p.national_id = mp.national_id
  AND p.master_patient_id IS NULL;

-- 5. Drop the UNIQUE constraint on patients.national_id
-- (same person can now appear in multiple events)
DO $$
BEGIN
    -- Drop unique index if it exists
    IF EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'patients_national_id_key') THEN
        ALTER TABLE patients DROP CONSTRAINT patients_national_id_key;
    END IF;
END $$;

-- Also drop qr_code_data unique constraint (same QR can appear in multiple events)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'patients_qr_code_data_key') THEN
        ALTER TABLE patients DROP CONSTRAINT patients_qr_code_data_key;
    END IF;
END $$;

-- 6. Add a composite unique constraint: same person can only be registered once per event
-- (But CAN be registered at multiple events)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_indexes WHERE indexname = 'idx_patients_national_event') THEN
        CREATE UNIQUE INDEX idx_patients_national_event ON patients(national_id, event_id);
    END IF;
END $$;

-- 7. Indexes
CREATE INDEX IF NOT EXISTS idx_master_patients_national_id ON master_patients(national_id);
CREATE INDEX IF NOT EXISTS idx_patients_master_id ON patients(master_patient_id);

-- 8. Trigger for updated_at on master_patients
DROP TRIGGER IF EXISTS update_master_patients_updated_at ON master_patients;
CREATE TRIGGER update_master_patients_updated_at
    BEFORE UPDATE ON master_patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DO $$ BEGIN RAISE NOTICE 'Migration complete: master_patients table created and backfilled'; END $$;
