 -- Charity Medical Screening System - Seed Data
-- Sample data for testing and development

-- Clear existing data (in reverse dependency order)
TRUNCATE TABLE medicine_stock_log, pharmacy_print_queue, prescription_items,
               prescriptions, medicines, ultrasound_results, patient_queue,
               ultrasound_rooms, doctors, patients, event_configuration
RESTART IDENTITY CASCADE;

-- 1. Insert Event Configuration
INSERT INTO event_configuration (event_name, event_date, location, age_threshold, num_ultrasound_rooms, num_doctors, is_active)
VALUES ('Charity Medical Screening 2026', '2026-01-17', 'Community Center - Main Hall', 40, 5, 5, TRUE);

-- 2. Insert Doctors
INSERT INTO doctors (doctor_name, specialty, phone_number, is_active) VALUES
('Dr. Sarah Johnson', 'General Medicine', '555-0101', TRUE),
('Dr. Michael Chen', 'Internal Medicine', '555-0102', TRUE),
('Dr. Emily Rodriguez', 'Family Medicine', '555-0103', TRUE),
('Dr. David Kim', 'General Practice', '555-0104', TRUE),
('Dr. Lisa Patel', 'Internal Medicine', '555-0105', TRUE);

-- 3. Insert Ultrasound Rooms
INSERT INTO ultrasound_rooms (room_number, location, is_active) VALUES
('US-1', 'Building A - Room 101', TRUE),
('US-2', 'Building A - Room 102', TRUE),
('US-3', 'Building A - Room 103', TRUE),
('US-4', 'Building B - Room 201', TRUE),
('US-5', 'Building B - Room 202', TRUE);

-- 4. Insert Medicines (50 common medicines)
INSERT INTO medicines (medicine_name, description, stock_quantity, unit, expiry_date) VALUES
-- Pain Relief & Fever
('Paracetamol 500mg', 'Analgesic and antipyretic', 10000, 'tablets', '2027-12-31'),
('Ibuprofen 400mg', 'Anti-inflammatory pain reliever', 5000, 'tablets', '2027-12-31'),
('Aspirin 100mg', 'Pain relief and blood thinner', 3000, 'tablets', '2027-06-30'),
('Diclofenac 50mg', 'NSAID for pain and inflammation', 2000, 'tablets', '2027-08-15'),

-- Antibiotics
('Amoxicillin 500mg', 'Broad-spectrum antibiotic', 8000, 'capsules', '2027-12-31'),
('Azithromycin 500mg', 'Macrolide antibiotic', 3000, 'tablets', '2027-10-31'),
('Ciprofloxacin 500mg', 'Fluoroquinolone antibiotic', 2500, 'tablets', '2027-09-30'),
('Cephalexin 500mg', 'Cephalosporin antibiotic', 2000, 'capsules', '2027-11-30'),
('Metronidazole 400mg', 'Antibiotic and antiprotozoal', 1500, 'tablets', '2027-07-31'),

-- Gastrointestinal
('Omeprazole 20mg', 'Proton pump inhibitor', 5000, 'capsules', '2027-12-31'),
('Ranitidine 150mg', 'H2 blocker for acid reflux', 3000, 'tablets', '2027-08-31'),
('Metoclopramide 10mg', 'Anti-nausea medication', 2000, 'tablets', '2027-09-30'),
('Loperamide 2mg', 'Anti-diarrheal', 1500, 'tablets', '2027-10-31'),
('Antacid Tablets', 'Calcium carbonate antacid', 4000, 'tablets', '2027-12-31'),

-- Vitamins & Supplements
('Vitamin C 1000mg', 'Ascorbic acid supplement', 8000, 'tablets', '2027-12-31'),
('Vitamin B Complex', 'B-vitamin supplement', 5000, 'tablets', '2027-12-31'),
('Vitamin D3 1000IU', 'Vitamin D supplement', 4000, 'tablets', '2027-12-31'),
('Folic Acid 5mg', 'Vitamin B9 supplement', 3000, 'tablets', '2027-11-30'),
('Iron Supplement 65mg', 'Ferrous sulfate', 2500, 'tablets', '2027-10-31'),
('Calcium 600mg', 'Calcium carbonate', 3000, 'tablets', '2027-12-31'),

-- Cardiovascular
('Amlodipine 5mg', 'Calcium channel blocker', 4000, 'tablets', '2027-12-31'),
('Losartan 50mg', 'Angiotensin receptor blocker', 3500, 'tablets', '2027-11-30'),
('Atenolol 50mg', 'Beta blocker', 3000, 'tablets', '2027-10-31'),
('Simvastatin 20mg', 'Statin for cholesterol', 3000, 'tablets', '2027-09-30'),
('Atorvastatin 10mg', 'Statin for cholesterol', 2500, 'tablets', '2027-12-31'),

-- Diabetes
('Metformin 500mg', 'Antidiabetic medication', 6000, 'tablets', '2027-12-31'),
('Glibenclamide 5mg', 'Sulfonylurea for diabetes', 2000, 'tablets', '2027-10-31'),

-- Respiratory
('Salbutamol Inhaler', 'Bronchodilator for asthma', 500, 'inhalers', '2027-12-31'),
('Cetirizine 10mg', 'Antihistamine for allergies', 4000, 'tablets', '2027-12-31'),
('Loratadine 10mg', 'Non-drowsy antihistamine', 3000, 'tablets', '2027-11-30'),
('Dextromethorphan Syrup', 'Cough suppressant', 1000, 'bottles', '2027-08-31'),

-- Dermatological
('Hydrocortisone Cream 1%', 'Topical corticosteroid', 800, 'tubes', '2027-09-30'),
('Clotrimazole Cream', 'Antifungal cream', 600, 'tubes', '2027-10-31'),
('Mupirocin Ointment', 'Topical antibiotic', 500, 'tubes', '2027-11-30'),

-- Eye & Ear
('Artificial Tears', 'Lubricating eye drops', 1000, 'bottles', '2027-12-31'),
('Ear Drops', 'Antibacterial ear drops', 500, 'bottles', '2027-09-30'),

-- Other Common Medications
('Diazepam 5mg', 'Anxiolytic and muscle relaxant', 1000, 'tablets', '2027-10-31'),
('Prednisolone 5mg', 'Corticosteroid', 1500, 'tablets', '2027-11-30'),
('Levothyroxine 100mcg', 'Thyroid hormone', 2000, 'tablets', '2027-12-31'),
('Furosemide 40mg', 'Loop diuretic', 1500, 'tablets', '2027-10-31'),
('Warfarin 5mg', 'Anticoagulant', 1000, 'tablets', '2027-09-30'),

-- Topical & First Aid
('Antiseptic Solution', 'Povidone-iodine solution', 500, 'bottles', '2027-12-31'),
('Gauze Pads', 'Sterile gauze pads', 2000, 'packs', '2027-12-31'),
('Bandages', 'Adhesive bandages assorted', 3000, 'boxes', '2027-12-31'),
('Alcohol Swabs', 'Isopropyl alcohol swabs', 5000, 'packs', '2027-12-31'),
('Cotton Wool', 'Sterile cotton wool', 1000, 'packs', '2027-12-31'),

-- Additional Common Medications
('Fluconazole 150mg', 'Antifungal medication', 1000, 'capsules', '2027-11-30'),
('Tramadol 50mg', 'Pain reliever', 1500, 'tablets', '2027-10-31'),
('Codeine 30mg', 'Pain reliever and cough suppressant', 1000, 'tablets', '2027-09-30'),
('Multivitamin', 'Daily multivitamin supplement', 4000, 'tablets', '2027-12-31');

-- 5. Insert Sample Patients (10 patients with mix of ages)
INSERT INTO patients (national_id, first_name, last_name, date_of_birth, age, gender, phone_number, qr_code_data, current_status) VALUES
-- Young patients (< 40)
('1234567890', 'John', 'Smith', '1995-03-15', 28, 'Male', '555-1001', 'QR-1234567890', 'Registered'),
('1234567891', 'Maria', 'Garcia', '1998-07-22', 25, 'Female', '555-1002', 'QR-1234567891', 'Registered'),
('1234567892', 'Ahmed', 'Hassan', '1992-11-30', 31, 'Male', '555-1003', 'QR-1234567892', 'Registered'),
('1234567893', 'Jennifer', 'Lee', '2000-05-18', 23, 'Female', '555-1004', 'QR-1234567893', 'Registered'),

-- Senior patients (>= 40)
('2234567890', 'Robert', 'Johnson', '1975-08-12', 48, 'Male', '555-2001', 'QR-2234567890', 'Registered'),
('2234567891', 'Patricia', 'Williams', '1970-02-25', 53, 'Female', '555-2002', 'QR-2234567891', 'Registered'),
('2234567892', 'Michael', 'Brown', '1965-12-08', 58, 'Male', '555-2003', 'QR-2234567892', 'Registered'),
('2234567893', 'Linda', 'Davis', '1960-09-14', 63, 'Female', '555-2004', 'QR-2234567893', 'Registered'),
('2234567894', 'James', 'Miller', '1955-04-20', 68, 'Male', '555-2005', 'QR-2234567894', 'Registered'),
('2234567895', 'Barbara', 'Wilson', '1950-01-30', 73, 'Female', '555-2006', 'QR-2234567895', 'Registered');

-- 6. Insert Sample Patient Queues (simulate some patients in queues)
-- Young patients go directly to doctor queue
INSERT INTO patient_queue (patient_id, queue_type, queue_number, assigned_doctor_id, status) VALUES
(1, 'Doctor', 1, 1, 'Waiting'),
(2, 'Doctor', 2, 2, 'Waiting'),
(3, 'Doctor', 3, 3, 'Waiting'),
(4, 'Doctor', 4, 1, 'Waiting');

-- Senior patients go to ultrasound queue first
INSERT INTO patient_queue (patient_id, queue_type, queue_number, assigned_room_id, status) VALUES
(5, 'Ultrasound', 1, 1, 'Waiting'),
(6, 'Ultrasound', 2, 2, 'Waiting'),
(7, 'Ultrasound', 3, 3, 'Waiting'),
(8, 'Ultrasound', 4, 4, 'Waiting'),
(9, 'Ultrasound', 5, 5, 'Waiting'),
(10, 'Ultrasound', 6, 1, 'Waiting');

-- Log initial medicine stock
INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by) VALUES
(1, 10000, 'Initial stock', 'System'),
(2, 5000, 'Initial stock', 'System'),
(3, 3000, 'Initial stock', 'System'),
(4, 2000, 'Initial stock', 'System'),
(5, 8000, 'Initial stock', 'System');

-- Success message
DO $$
BEGIN
    RAISE NOTICE 'Database seeded successfully!';
    RAISE NOTICE 'Event: Charity Medical Screening 2026';
    RAISE NOTICE 'Doctors: 5 | Ultrasound Rooms: 5 | Medicines: 50 | Patients: 10';
END $$;
