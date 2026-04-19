-- ============================================================================
-- Medicine Stock Soft Reservation System
-- ============================================================================
-- This script implements a soft reservation system where:
-- - Doctors see "available" stock (total - reserved)
-- - When prescribing, stock is "reserved" but not deducted
-- - Pharmacists see both total stock and reservations
-- - Pharmacists can override reservations if needed
-- - Reservations expire after configurable time
-- ============================================================================

-- Step 1: Add reserved_quantity column to medicines table
ALTER TABLE medicines
ADD COLUMN IF NOT EXISTS reserved_quantity INTEGER DEFAULT 0 NOT NULL;

-- Step 2: Add constraint to ensure reserved doesn't exceed stock
ALTER TABLE medicines
DROP CONSTRAINT IF EXISTS medicines_reserved_check;

ALTER TABLE medicines
ADD CONSTRAINT medicines_reserved_check
CHECK (reserved_quantity >= 0 AND reserved_quantity <= stock_quantity);

-- Step 3: Create computed column view for available quantity
CREATE OR REPLACE VIEW medicine_availability AS
SELECT
    m.medicine_id,
    m.medicine_name,
    m.stock_quantity AS total_stock,
    m.reserved_quantity,
    (m.stock_quantity - m.reserved_quantity) AS available_quantity,
    m.version,
    m.updated_at,
    CASE
        WHEN m.stock_quantity = 0 THEN 'Out of Stock'
        WHEN (m.stock_quantity - m.reserved_quantity) <= 0 THEN 'All Reserved'
        WHEN (m.stock_quantity - m.reserved_quantity) < 50 THEN 'Low Stock'
        ELSE 'Available'
    END AS stock_status
FROM medicines m
ORDER BY m.medicine_name;

-- Step 4: Create prescription_items table to track individual medicine items
-- This links prescriptions to specific medicines with quantities and reservation status
CREATE TABLE IF NOT EXISTS prescription_items (
    item_id SERIAL PRIMARY KEY,
    prescription_id INTEGER NOT NULL REFERENCES prescriptions(prescription_id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    reserved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reservation_status VARCHAR(20) DEFAULT 'Reserved'
        CHECK (reservation_status IN ('Reserved', 'Dispensed', 'Cancelled', 'Expired')),
    dispensed_at TIMESTAMP,
    dispensed_by VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_prescription_items_prescription
    ON prescription_items(prescription_id);
CREATE INDEX IF NOT EXISTS idx_prescription_items_medicine
    ON prescription_items(medicine_id);
CREATE INDEX IF NOT EXISTS idx_prescription_items_status
    ON prescription_items(reservation_status);
CREATE INDEX IF NOT EXISTS idx_prescription_items_reserved_at
    ON prescription_items(reserved_at);

-- Step 5: Create function to reserve stock (called when doctor prescribes)
CREATE OR REPLACE FUNCTION reserve_medicine_stock(
    p_prescription_id INTEGER,
    p_medicine_id INTEGER,
    p_quantity INTEGER,
    p_prescribed_by VARCHAR(100) DEFAULT NULL
) RETURNS TABLE(
    success BOOLEAN,
    available_before INTEGER,
    available_after INTEGER,
    error_message TEXT
) AS $$
DECLARE
    v_current_stock INTEGER;
    v_current_reserved INTEGER;
    v_available INTEGER;
BEGIN
    -- Lock the medicine row
    SELECT stock_quantity, reserved_quantity
    INTO v_current_stock, v_current_reserved
    FROM medicines
    WHERE medicine_id = p_medicine_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, 0, 'Medicine not found'::TEXT;
        RETURN;
    END IF;

    -- Calculate available
    v_available := v_current_stock - v_current_reserved;

    -- Check if enough available
    IF v_available < p_quantity THEN
        RETURN QUERY SELECT FALSE, v_available, v_available,
            ('Insufficient stock. Available: ' || v_available || ', Requested: ' || p_quantity)::TEXT;
        RETURN;
    END IF;

    -- Add reservation
    UPDATE medicines
    SET reserved_quantity = reserved_quantity + p_quantity,
        updated_at = CURRENT_TIMESTAMP
    WHERE medicine_id = p_medicine_id;

    -- Create prescription item record
    INSERT INTO prescription_items (
        prescription_id,
        medicine_id,
        quantity,
        reservation_status,
        notes
    ) VALUES (
        p_prescription_id,
        p_medicine_id,
        p_quantity,
        'Reserved',
        'Reserved by ' || COALESCE(p_prescribed_by, 'doctor')
    );

    -- Log the reservation
    INSERT INTO medicine_stock_log (
        medicine_id,
        change_amount,
        reason,
        prescription_id,
        performed_by,
        previous_quantity,
        new_quantity
    ) VALUES (
        p_medicine_id,
        0,  -- No actual stock change, just reservation
        'Reserved for prescription #' || p_prescription_id,
        p_prescription_id,
        p_prescribed_by,
        v_current_stock,
        v_current_stock  -- Stock unchanged, only reserved
    );

    RETURN QUERY SELECT TRUE, v_available, (v_available - p_quantity), NULL::TEXT;
END;
$$ LANGUAGE plpgsql;

-- Step 6: Create function to dispense (called when pharmacist dispenses)
-- This converts reservation to actual stock deduction
CREATE OR REPLACE FUNCTION dispense_reserved_medicine(
    p_item_id INTEGER,
    p_dispensed_by VARCHAR(100)
) RETURNS TABLE(
    success BOOLEAN,
    new_stock INTEGER,
    error_message TEXT
) AS $$
DECLARE
    v_medicine_id INTEGER;
    v_quantity INTEGER;
    v_status VARCHAR(20);
    v_prescription_id INTEGER;
    v_current_stock INTEGER;
BEGIN
    -- Get prescription item details and lock
    SELECT medicine_id, quantity, reservation_status, prescription_id
    INTO v_medicine_id, v_quantity, v_status, v_prescription_id
    FROM prescription_items
    WHERE item_id = p_item_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, 'Prescription item not found'::TEXT;
        RETURN;
    END IF;

    -- Check status
    IF v_status = 'Dispensed' THEN
        RETURN QUERY SELECT FALSE, 0, 'Item already dispensed'::TEXT;
        RETURN;
    END IF;

    IF v_status = 'Cancelled' THEN
        RETURN QUERY SELECT FALSE, 0, 'Reservation was cancelled'::TEXT;
        RETURN;
    END IF;

    -- Lock the medicine row
    SELECT stock_quantity
    INTO v_current_stock
    FROM medicines
    WHERE medicine_id = v_medicine_id
    FOR UPDATE;

    -- Deduct from actual stock and release reservation
    UPDATE medicines
    SET stock_quantity = stock_quantity - v_quantity,
        reserved_quantity = reserved_quantity - v_quantity,
        version = version + 1,
        updated_at = CURRENT_TIMESTAMP
    WHERE medicine_id = v_medicine_id;

    -- Update prescription item status
    UPDATE prescription_items
    SET reservation_status = 'Dispensed',
        dispensed_at = CURRENT_TIMESTAMP,
        dispensed_by = p_dispensed_by,
        updated_at = CURRENT_TIMESTAMP
    WHERE item_id = p_item_id;

    -- Log the actual dispensing
    INSERT INTO medicine_stock_log (
        medicine_id,
        change_amount,
        reason,
        prescription_id,
        performed_by,
        previous_quantity,
        new_quantity
    ) VALUES (
        v_medicine_id,
        -v_quantity,
        'Dispensed for prescription #' || v_prescription_id,
        v_prescription_id,
        p_dispensed_by,
        v_current_stock,
        v_current_stock - v_quantity
    );

    RETURN QUERY SELECT TRUE, (v_current_stock - v_quantity), NULL::TEXT;
END;
$$ LANGUAGE plpgsql;

-- Step 7: Create function to cancel reservation
-- Called when prescription is cancelled or expired
CREATE OR REPLACE FUNCTION cancel_medicine_reservation(
    p_item_id INTEGER,
    p_cancelled_by VARCHAR(100),
    p_reason VARCHAR(255) DEFAULT 'Cancelled'
) RETURNS TABLE(
    success BOOLEAN,
    released_quantity INTEGER,
    error_message TEXT
) AS $$
DECLARE
    v_medicine_id INTEGER;
    v_quantity INTEGER;
    v_status VARCHAR(20);
    v_prescription_id INTEGER;
BEGIN
    -- Get prescription item details
    SELECT medicine_id, quantity, reservation_status, prescription_id
    INTO v_medicine_id, v_quantity, v_status, v_prescription_id
    FROM prescription_items
    WHERE item_id = p_item_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, 'Prescription item not found'::TEXT;
        RETURN;
    END IF;

    IF v_status != 'Reserved' THEN
        RETURN QUERY SELECT FALSE, 0, ('Cannot cancel: status is ' || v_status)::TEXT;
        RETURN;
    END IF;

    -- Release the reservation
    UPDATE medicines
    SET reserved_quantity = reserved_quantity - v_quantity,
        updated_at = CURRENT_TIMESTAMP
    WHERE medicine_id = v_medicine_id;

    -- Update prescription item status
    UPDATE prescription_items
    SET reservation_status = 'Cancelled',
        notes = COALESCE(notes || '; ', '') || p_reason || ' by ' || p_cancelled_by,
        updated_at = CURRENT_TIMESTAMP
    WHERE item_id = p_item_id;

    -- Log the cancellation
    INSERT INTO medicine_stock_log (
        medicine_id,
        change_amount,
        reason,
        prescription_id,
        performed_by
    ) VALUES (
        v_medicine_id,
        0,  -- No stock change
        'Reservation cancelled: ' || p_reason,
        v_prescription_id,
        p_cancelled_by
    );

    RETURN QUERY SELECT TRUE, v_quantity, NULL::TEXT;
END;
$$ LANGUAGE plpgsql;

-- Step 8: Create function to dispense without reservation (pharmacist override)
-- Used when pharmacist needs to dispense something not reserved
CREATE OR REPLACE FUNCTION dispense_medicine_direct(
    p_medicine_id INTEGER,
    p_quantity INTEGER,
    p_prescription_id INTEGER,
    p_dispensed_by VARCHAR(100),
    p_reason VARCHAR(255) DEFAULT 'Direct dispense (no reservation)'
) RETURNS TABLE(
    success BOOLEAN,
    new_stock INTEGER,
    new_version INTEGER,
    error_message TEXT
) AS $$
DECLARE
    v_current_stock INTEGER;
    v_current_reserved INTEGER;
    v_new_version INTEGER;
BEGIN
    -- Lock the medicine row
    SELECT stock_quantity, reserved_quantity, version
    INTO v_current_stock, v_current_reserved, v_new_version
    FROM medicines
    WHERE medicine_id = p_medicine_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, 0, 'Medicine not found'::TEXT;
        RETURN;
    END IF;

    -- Check if enough physical stock
    IF v_current_stock < p_quantity THEN
        RETURN QUERY SELECT FALSE, 0, 0,
            ('Insufficient stock. Available: ' || v_current_stock || ', Required: ' || p_quantity)::TEXT;
        RETURN;
    END IF;

    -- Deduct from stock
    v_new_version := v_new_version + 1;

    UPDATE medicines
    SET stock_quantity = stock_quantity - p_quantity,
        version = v_new_version,
        updated_at = CURRENT_TIMESTAMP
    WHERE medicine_id = p_medicine_id;

    -- Create prescription item record (already dispensed)
    INSERT INTO prescription_items (
        prescription_id,
        medicine_id,
        quantity,
        reservation_status,
        dispensed_at,
        dispensed_by,
        notes
    ) VALUES (
        p_prescription_id,
        p_medicine_id,
        p_quantity,
        'Dispensed',
        CURRENT_TIMESTAMP,
        p_dispensed_by,
        p_reason
    );

    -- Log the dispensing
    INSERT INTO medicine_stock_log (
        medicine_id,
        change_amount,
        reason,
        prescription_id,
        performed_by,
        previous_quantity,
        new_quantity
    ) VALUES (
        p_medicine_id,
        -p_quantity,
        p_reason,
        p_prescription_id,
        p_dispensed_by,
        v_current_stock,
        v_current_stock - p_quantity
    );

    RETURN QUERY SELECT TRUE, (v_current_stock - p_quantity), v_new_version, NULL::TEXT;
END;
$$ LANGUAGE plpgsql;

-- Step 9: Create function to expire old reservations
-- Should be run periodically (e.g., every hour via cron job)
CREATE OR REPLACE FUNCTION expire_old_reservations(
    p_hours_old INTEGER DEFAULT 24
) RETURNS TABLE(
    expired_count INTEGER,
    released_quantity INTEGER
) AS $$
DECLARE
    v_expired_count INTEGER := 0;
    v_released_quantity INTEGER := 0;
    v_item RECORD;
BEGIN
    -- Find and expire old reservations
    FOR v_item IN
        SELECT item_id, medicine_id, quantity
        FROM prescription_items
        WHERE reservation_status = 'Reserved'
          AND reserved_at < NOW() - (p_hours_old || ' hours')::INTERVAL
        FOR UPDATE
    LOOP
        -- Release the reservation
        UPDATE medicines
        SET reserved_quantity = reserved_quantity - v_item.quantity,
            updated_at = CURRENT_TIMESTAMP
        WHERE medicine_id = v_item.medicine_id;

        -- Mark as expired
        UPDATE prescription_items
        SET reservation_status = 'Expired',
            notes = COALESCE(notes || '; ', '') || 'Auto-expired after ' || p_hours_old || ' hours',
            updated_at = CURRENT_TIMESTAMP
        WHERE item_id = v_item.item_id;

        v_expired_count := v_expired_count + 1;
        v_released_quantity := v_released_quantity + v_item.quantity;
    END LOOP;

    RETURN QUERY SELECT v_expired_count, v_released_quantity;
END;
$$ LANGUAGE plpgsql;

-- Step 10: Create view for doctors showing available stock
CREATE OR REPLACE VIEW medicine_for_doctors AS
SELECT
    m.medicine_id,
    m.medicine_name,
    (m.stock_quantity - m.reserved_quantity) AS available_quantity,
    CASE
        WHEN m.stock_quantity = 0 THEN 'Out of Stock'
        WHEN (m.stock_quantity - m.reserved_quantity) <= 0 THEN 'Fully Reserved'
        WHEN (m.stock_quantity - m.reserved_quantity) < 20 THEN 'Low Stock - Consider Alternative'
        ELSE 'Available'
    END AS availability_status,
    m.dosage_form,
    m.unit
FROM medicines m
WHERE m.stock_quantity > 0
ORDER BY m.medicine_name;

-- Step 11: Create view for pharmacists showing full details
CREATE OR REPLACE VIEW medicine_for_pharmacists AS
SELECT
    m.medicine_id,
    m.medicine_name,
    m.stock_quantity AS total_physical_stock,
    m.reserved_quantity AS pending_prescriptions,
    (m.stock_quantity - m.reserved_quantity) AS available_for_new_prescriptions,
    m.version,
    m.updated_at AS last_updated,
    CASE
        WHEN m.stock_quantity = 0 THEN 'OUT_OF_STOCK'
        WHEN m.reserved_quantity > 0 THEN 'HAS_RESERVATIONS'
        WHEN m.stock_quantity < 50 THEN 'LOW_STOCK'
        ELSE 'NORMAL'
    END AS status,
    m.dosage_form,
    m.unit
FROM medicines m
ORDER BY m.medicine_name;

-- Step 12: Create view to see pending reservations by prescription
CREATE OR REPLACE VIEW pending_reservations AS
SELECT
    pi.item_id,
    pi.prescription_id,
    p.patient_id,
    pat.first_name || ' ' || pat.last_name AS patient_name,
    m.medicine_id,
    m.medicine_name,
    pi.quantity,
    pi.reserved_at,
    EXTRACT(EPOCH FROM (NOW() - pi.reserved_at))/3600 AS hours_since_reserved,
    pi.reservation_status,
    d.doctor_name AS prescribed_by
FROM prescription_items pi
JOIN medicines m ON pi.medicine_id = m.medicine_id
JOIN prescriptions p ON pi.prescription_id = p.prescription_id
JOIN patients pat ON p.patient_id = pat.patient_id
LEFT JOIN doctors d ON p.doctor_id = d.doctor_id
WHERE pi.reservation_status = 'Reserved'
ORDER BY pi.reserved_at ASC;

-- Step 13: Add comments
COMMENT ON VIEW medicine_for_doctors IS
'Stock view for doctors - shows only available quantity (excludes reservations)';

COMMENT ON VIEW medicine_for_pharmacists IS
'Stock view for pharmacists - shows total stock, reservations, and available separately';

COMMENT ON VIEW pending_reservations IS
'Shows all pending medicine reservations that have not been dispensed';

COMMENT ON FUNCTION reserve_medicine_stock IS
'Creates a soft reservation when doctor prescribes medication';

COMMENT ON FUNCTION dispense_reserved_medicine IS
'Converts a reservation into actual stock deduction when pharmacist dispenses';

COMMENT ON FUNCTION cancel_medicine_reservation IS
'Cancels a reservation and releases the stock back to available';

COMMENT ON FUNCTION dispense_medicine_direct IS
'Pharmacist override - dispense without prior reservation';

COMMENT ON FUNCTION expire_old_reservations IS
'Expires reservations older than specified hours - run periodically';

-- ============================================================================
-- Usage Examples
-- ============================================================================
/*

-- DOCTOR WORKFLOW:
-- 1. Doctor views available stock
SELECT * FROM medicine_for_doctors WHERE medicine_name ILIKE '%paracetamol%';

-- 2. Doctor prescribes (creates reservation)
SELECT * FROM reserve_medicine_stock(
    p_prescription_id := 123,
    p_medicine_id := 1,
    p_quantity := 10,
    p_prescribed_by := 'dr_sarah'
);


-- PHARMACIST WORKFLOW:
-- 1. Pharmacist views full stock picture
SELECT * FROM medicine_for_pharmacists WHERE medicine_id = 1;

-- 2. Pharmacist views pending reservations
SELECT * FROM pending_reservations WHERE prescription_id = 123;

-- 3a. Normal case: Dispense reserved item
SELECT * FROM dispense_reserved_medicine(
    p_item_id := 1,  -- prescription_items.item_id
    p_dispensed_by := 'pharmacist_jane'
);

-- 3b. Override case: Dispense different quantity or without reservation
SELECT * FROM dispense_medicine_direct(
    p_medicine_id := 1,
    p_quantity := 5,
    p_prescription_id := 123,
    p_dispensed_by := 'pharmacist_jane',
    p_reason := 'Partial dispense - patient requested half quantity'
);

-- 4. Cancel reservation if needed
SELECT * FROM cancel_medicine_reservation(
    p_item_id := 1,
    p_cancelled_by := 'pharmacist_jane',
    p_reason := 'Patient did not pick up'
);


-- ADMIN/CRON WORKFLOW:
-- Expire reservations older than 24 hours
SELECT * FROM expire_old_reservations(24);

*/

COMMIT;
