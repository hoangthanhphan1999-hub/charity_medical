-- Authentication and Authorization Schema
-- Add-on for Charity Medical Screening System

-- 1. Users Table (Authentication)
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    role VARCHAR(20) NOT NULL CHECK (role IN
        ('admin', 'doctor', 'pharmacist', 'receptionist', 'ultrasound_tech', 'manager')),
    is_active BOOLEAN DEFAULT TRUE,
    must_change_password BOOLEAN DEFAULT FALSE,
    last_login TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Activity Log Table (Audit Trail)
CREATE TABLE IF NOT EXISTS activity_log (
    log_id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50),
    entity_id INTEGER,
    details TEXT,
    ip_address VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. QR Code Inventory Table (Pre-generated QR codes)
CREATE TABLE IF NOT EXISTS qr_code_inventory (
    qr_id SERIAL PRIMARY KEY,
    qr_code_data VARCHAR(255) UNIQUE NOT NULL,
    status VARCHAR(20) DEFAULT 'Available' CHECK (status IN ('Available', 'Assigned', 'Used')),
    assigned_to_patient_id INTEGER REFERENCES patients(patient_id) ON DELETE SET NULL,
    generated_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    assigned_at TIMESTAMP
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_activity_log_user ON activity_log(user_id);
CREATE INDEX IF NOT EXISTS idx_activity_log_created ON activity_log(created_at);
CREATE INDEX IF NOT EXISTS idx_qr_inventory_status ON qr_code_inventory(status);
CREATE INDEX IF NOT EXISTS idx_qr_inventory_data ON qr_code_inventory(qr_code_data);

-- Modify existing tables to add user tracking
ALTER TABLE doctors ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_doctors_user_id ON doctors(user_id) WHERE user_id IS NOT NULL;

ALTER TABLE medicine_stock_log ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL;

ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS created_by_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL;

-- Trigger function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger for users table
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert default admin user (password: admin123)
-- Password hash generated with werkzeug.security.generate_password_hash('admin123')
INSERT INTO users (username, password_hash, full_name, role, is_active, must_change_password)
VALUES (
    'admin',
    'scrypt:32768:8:1$u2iYxfzC2vCBHRwZ$5d4cd3b8018419b15dc0049cb33c8af430234cc2c2b90b406e250a94d8f344cbdcafde56100d32dc28f846fa8fe0c1e95c57d6a0ce87c778a46d8846f9957d74',
    'System Administrator',
    'admin',
    TRUE,
    TRUE
) ON CONFLICT (username) DO NOTHING;

-- Log the schema update
INSERT INTO activity_log (user_id, action, details, ip_address)
SELECT user_id, 'schema_updated', 'Authentication schema applied', 'system'
FROM users WHERE username = 'admin'
LIMIT 1;
