-- Migration: Add doctor and staff assignments to ultrasound rooms
-- Each ultrasound room at an event has:
--   - A doctor who performs the ultrasound
--   - A staff member who listens and records the results

ALTER TABLE event_ultrasound_rooms
    ADD COLUMN IF NOT EXISTS assigned_doctor_id INTEGER REFERENCES doctors(doctor_id),
    ADD COLUMN IF NOT EXISTS assigned_staff_id INTEGER REFERENCES users(user_id);

-- Done
DO $$ BEGIN RAISE NOTICE 'Migration complete: added assigned_doctor_id and assigned_staff_id to event_ultrasound_rooms'; END $$;
