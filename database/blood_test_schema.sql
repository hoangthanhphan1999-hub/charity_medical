-- Blood Test System Schema
-- Handles blood test orders and results

-- Blood test orders table
CREATE TABLE IF NOT EXISTS blood_test_orders (
    order_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    ordered_by_doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id),
    ordered_by_user_id INTEGER REFERENCES users(user_id),
    test_types TEXT NOT NULL, -- JSON array of test types requested
    status VARCHAR(20) NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'In Progress', 'Completed', 'Cancelled')),
    priority VARCHAR(20) DEFAULT 'Normal' CHECK (priority IN ('Normal', 'Urgent', 'STAT')),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Blood test results table
CREATE TABLE IF NOT EXISTS blood_test_results (
    result_id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES blood_test_orders(order_id),
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    test_type VARCHAR(100) NOT NULL,
    test_name VARCHAR(255) NOT NULL,
    result_value VARCHAR(255),
    unit VARCHAR(50),
    reference_range VARCHAR(100),
    is_abnormal BOOLEAN DEFAULT FALSE,
    performed_by_user_id INTEGER REFERENCES users(user_id),
    performed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Update patient_queue table to support blood test queue
-- This uses existing patient_queue table but adds blood test as a queue type
-- The queue_type can now be: 'Registration', 'Doctor', 'Ultrasound', 'Pharmacy', 'Blood Test'

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_blood_test_orders_patient ON blood_test_orders(patient_id);
CREATE INDEX IF NOT EXISTS idx_blood_test_orders_status ON blood_test_orders(status);
CREATE INDEX IF NOT EXISTS idx_blood_test_orders_date ON blood_test_orders(created_at);
CREATE INDEX IF NOT EXISTS idx_blood_test_results_order ON blood_test_results(order_id);
CREATE INDEX IF NOT EXISTS idx_blood_test_results_patient ON blood_test_results(patient_id);

-- Common blood test types reference data
CREATE TABLE IF NOT EXISTS blood_test_types (
    test_type_id SERIAL PRIMARY KEY,
    category VARCHAR(100) NOT NULL, -- CBC, Metabolic Panel, Lipid Panel, etc.
    test_name VARCHAR(255) NOT NULL,
    test_code VARCHAR(50),
    unit VARCHAR(50),
    reference_range_male VARCHAR(100),
    reference_range_female VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert common blood test types
INSERT INTO blood_test_types (category, test_name, test_code, unit, reference_range_male, reference_range_female) VALUES
-- Complete Blood Count (CBC)
('CBC', 'White Blood Cell Count', 'WBC', '10^9/L', '4.5-11.0', '4.5-11.0'),
('CBC', 'Red Blood Cell Count', 'RBC', '10^12/L', '4.5-5.9', '4.1-5.1'),
('CBC', 'Hemoglobin', 'HGB', 'g/dL', '13.5-17.5', '12.0-15.5'),
('CBC', 'Hematocrit', 'HCT', '%', '41-53', '36-46'),
('CBC', 'Platelet Count', 'PLT', '10^9/L', '150-400', '150-400'),

-- Basic Metabolic Panel
('Metabolic Panel', 'Glucose', 'GLU', 'mg/dL', '70-100', '70-100'),
('Metabolic Panel', 'Blood Urea Nitrogen', 'BUN', 'mg/dL', '7-20', '7-20'),
('Metabolic Panel', 'Creatinine', 'CREAT', 'mg/dL', '0.7-1.3', '0.6-1.1'),
('Metabolic Panel', 'Sodium', 'Na', 'mmol/L', '136-145', '136-145'),
('Metabolic Panel', 'Potassium', 'K', 'mmol/L', '3.5-5.0', '3.5-5.0'),

-- Lipid Panel
('Lipid Panel', 'Total Cholesterol', 'CHOL', 'mg/dL', '<200', '<200'),
('Lipid Panel', 'LDL Cholesterol', 'LDL', 'mg/dL', '<100', '<100'),
('Lipid Panel', 'HDL Cholesterol', 'HDL', 'mg/dL', '>40', '>50'),
('Lipid Panel', 'Triglycerides', 'TRIG', 'mg/dL', '<150', '<150'),

-- Liver Function
('Liver Function', 'ALT', 'ALT', 'U/L', '7-55', '7-45'),
('Liver Function', 'AST', 'AST', 'U/L', '8-48', '8-43'),
('Liver Function', 'Bilirubin Total', 'TBIL', 'mg/dL', '0.1-1.2', '0.1-1.2'),

-- Thyroid Function
('Thyroid Function', 'TSH', 'TSH', 'mIU/L', '0.4-4.0', '0.4-4.0'),
('Thyroid Function', 'T4 Free', 'FT4', 'ng/dL', '0.8-1.8', '0.8-1.8')
ON CONFLICT DO NOTHING;

COMMENT ON TABLE blood_test_orders IS 'Orders for blood tests from doctors';
COMMENT ON TABLE blood_test_results IS 'Results of completed blood tests';
COMMENT ON TABLE blood_test_types IS 'Reference data for available blood tests';
