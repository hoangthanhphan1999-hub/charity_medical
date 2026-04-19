-- Doctor Tables/Rooms Schema
-- Similar to ultrasound_rooms but for doctor consultation areas

-- Create doctor_tables table
CREATE TABLE IF NOT EXISTS doctor_tables (
    table_id SERIAL PRIMARY KEY,
    table_number VARCHAR(50) NOT NULL,
    table_name VARCHAR(100),
    location VARCHAR(100),
    assigned_doctor_id INTEGER REFERENCES doctors(doctor_id) ON DELETE SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Add assigned_table_id column to patient_queue if not exists
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'patient_queue' AND column_name = 'assigned_table_id'
    ) THEN
        ALTER TABLE patient_queue
        ADD COLUMN assigned_table_id INTEGER REFERENCES doctor_tables(table_id) ON DELETE SET NULL;
    END IF;
END $$;

-- Create index for better query performance
CREATE INDEX IF NOT EXISTS idx_patient_queue_table ON patient_queue(assigned_table_id);
CREATE INDEX IF NOT EXISTS idx_doctor_tables_doctor ON doctor_tables(assigned_doctor_id);

-- Create trigger for updated_at
DROP TRIGGER IF EXISTS update_doctor_tables_updated_at ON doctor_tables;
CREATE TRIGGER update_doctor_tables_updated_at
    BEFORE UPDATE ON doctor_tables
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Insert sample doctor tables (can be modified via admin interface)
INSERT INTO doctor_tables (table_number, table_name, location, is_active)
VALUES
    ('T1', 'Table 1', 'Main Hall - Left', TRUE),
    ('T2', 'Table 2', 'Main Hall - Center', TRUE),
    ('T3', 'Table 3', 'Main Hall - Right', TRUE),
    ('T4', 'Table 4', 'Room A', TRUE),
    ('T5', 'Table 5', 'Room B', TRUE)
ON CONFLICT DO NOTHING;

-- Log the schema update
INSERT INTO activity_log (user_id, action, details, ip_address)
SELECT user_id, 'schema_updated', 'Doctor tables schema applied', 'system'
FROM users WHERE username = 'admin'
LIMIT 1;
