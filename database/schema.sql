-- Charity Medical Screening System Database Schema
-- PostgreSQL 15+

-- Drop existing tables if they exist (in reverse dependency order)
DROP TABLE IF EXISTS medicine_stock_log CASCADE;
DROP TABLE IF EXISTS pharmacy_print_queue CASCADE;
DROP TABLE IF EXISTS prescription_items CASCADE;
DROP TABLE IF EXISTS medicines CASCADE;
DROP TABLE IF EXISTS prescriptions CASCADE;
DROP TABLE IF EXISTS ultrasound_results CASCADE;
DROP TABLE IF EXISTS patient_queue CASCADE;
DROP TABLE IF EXISTS ultrasound_rooms CASCADE;
DROP TABLE IF EXISTS doctors CASCADE;
DROP TABLE IF EXISTS patients CASCADE;
DROP TABLE IF EXISTS event_configuration CASCADE;

-- 1. Event Configuration Table
CREATE TABLE event_configuration (
    config_id SERIAL PRIMARY KEY,
    event_name VARCHAR(255) NOT NULL,
    event_date DATE NOT NULL,
    location VARCHAR(255),
    age_threshold INTEGER DEFAULT 40,
    num_ultrasound_rooms INTEGER DEFAULT 5,
    num_doctors INTEGER DEFAULT 3,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Patients Table
CREATE TABLE patients (
    patient_id SERIAL PRIMARY KEY,
    national_id VARCHAR(50) UNIQUE,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    date_of_birth DATE NOT NULL,
    age INTEGER NOT NULL,
    gender VARCHAR(20) NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    phone_number VARCHAR(20),
    qr_code_data VARCHAR(255) UNIQUE NOT NULL,
    current_status VARCHAR(50) DEFAULT 'Registered' CHECK (current_status IN
        ('Registered', 'In Ultrasound Queue', 'In Ultrasound', 'In Doctor Queue',
         'With Doctor', 'In Pharmacy Queue', 'Completed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Doctors Table
CREATE TABLE doctors (
    doctor_id SERIAL PRIMARY KEY,
    doctor_name VARCHAR(255) NOT NULL,
    specialty VARCHAR(100),
    phone_number VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Ultrasound Rooms Table
CREATE TABLE ultrasound_rooms (
    room_id SERIAL PRIMARY KEY,
    room_number VARCHAR(50) NOT NULL,
    location VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Patient Queue Table
CREATE TABLE patient_queue (
    queue_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    queue_type VARCHAR(20) NOT NULL CHECK (queue_type IN ('Doctor', 'Ultrasound')),
    queue_number INTEGER NOT NULL,
    assigned_doctor_id INTEGER REFERENCES doctors(doctor_id) ON DELETE SET NULL,
    assigned_room_id INTEGER REFERENCES ultrasound_rooms(room_id) ON DELETE SET NULL,
    status VARCHAR(20) DEFAULT 'Waiting' CHECK (status IN ('Waiting', 'In Progress', 'Completed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Ultrasound Results Table
CREATE TABLE ultrasound_results (
    result_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    room_id INTEGER REFERENCES ultrasound_rooms(room_id) ON DELETE SET NULL,
    findings TEXT NOT NULL,
    technician_notes TEXT,
    image_url VARCHAR(500),
    performed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. Prescriptions Table
CREATE TABLE prescriptions (
    prescription_id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    chief_complaint TEXT,
    diagnosis TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 8. Medicines Table
CREATE TABLE medicines (
    medicine_id SERIAL PRIMARY KEY,
    medicine_name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    stock_quantity INTEGER DEFAULT 0 CHECK (stock_quantity >= 0),
    unit VARCHAR(50) DEFAULT 'tablets',
    expiry_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 9. Prescription Items Table
CREATE TABLE prescription_items (
    item_id SERIAL PRIMARY KEY,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(prescription_id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    dosage VARCHAR(100),
    frequency VARCHAR(100),
    duration VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 10. Pharmacy Print Queue Table
CREATE TABLE pharmacy_print_queue (
    queue_id SERIAL PRIMARY KEY,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(prescription_id) ON DELETE CASCADE,
    status VARCHAR(20) DEFAULT 'Pending' CHECK (status IN ('Pending', 'Printed')),
    printed_by VARCHAR(100),
    printed_at TIMESTAMP,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 11. Medicine Stock Log Table
CREATE TABLE medicine_stock_log (
    log_id SERIAL PRIMARY KEY,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE CASCADE,
    change_amount INTEGER NOT NULL,
    reason VARCHAR(255) NOT NULL,
    prescription_id INTEGER REFERENCES prescriptions(prescription_id) ON DELETE SET NULL,
    performed_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better query performance
CREATE INDEX idx_patients_national_id ON patients(national_id);
CREATE INDEX idx_patients_qr_code ON patients(qr_code_data);
CREATE INDEX idx_patients_status ON patients(current_status);
CREATE INDEX idx_patient_queue_patient_id ON patient_queue(patient_id);
CREATE INDEX idx_patient_queue_type_status ON patient_queue(queue_type, status);
CREATE INDEX idx_patient_queue_doctor ON patient_queue(assigned_doctor_id);
CREATE INDEX idx_patient_queue_room ON patient_queue(assigned_room_id);
CREATE INDEX idx_prescriptions_patient ON prescriptions(patient_id);
CREATE INDEX idx_prescriptions_doctor ON prescriptions(doctor_id);
CREATE INDEX idx_prescription_items_prescription ON prescription_items(prescription_id);
CREATE INDEX idx_prescription_items_medicine ON prescription_items(medicine_id);
CREATE INDEX idx_pharmacy_queue_status ON pharmacy_print_queue(status);
CREATE INDEX idx_ultrasound_results_patient ON ultrasound_results(patient_id);
CREATE INDEX idx_medicine_stock_log_medicine ON medicine_stock_log(medicine_id);

-- Create function to auto-update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create triggers for updated_at columns
CREATE TRIGGER update_event_configuration_updated_at
    BEFORE UPDATE ON event_configuration
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_patients_updated_at
    BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_patient_queue_updated_at
    BEFORE UPDATE ON patient_queue
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_medicines_updated_at
    BEFORE UPDATE ON medicines
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Grant permissions (adjust as needed for your setup)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO charity_medical_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO charity_medical_user;
