-- ============================================================================
-- Medicine Stock Concurrency Control & Versioning Fix
-- ============================================================================
-- This script adds proper concurrency control and versioning to prevent
-- race conditions when multiple pharmacists access stock simultaneously
-- ============================================================================

-- Step 1: Add version column to medicines table for optimistic locking
ALTER TABLE medicines
ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 0 NOT NULL;

-- Step 2: Add check constraint to prevent negative stock
ALTER TABLE medicines
DROP CONSTRAINT IF EXISTS medicines_stock_check;

ALTER TABLE medicines
ADD CONSTRAINT medicines_stock_check
CHECK (stock_quantity >= 0);

-- Step 3: Add previous_quantity column to stock log for better auditing
ALTER TABLE medicine_stock_log
ADD COLUMN IF NOT EXISTS previous_quantity INTEGER,
ADD COLUMN IF NOT EXISTS new_quantity INTEGER;

-- Step 4: Create index on version for optimistic locking queries
CREATE INDEX IF NOT EXISTS idx_medicines_version
ON medicines(medicine_id, version);

-- Step 5: Add stock_before and stock_after to medicine_stock_log
-- This helps track the exact state at each transaction
COMMENT ON COLUMN medicine_stock_log.previous_quantity IS
'Stock quantity before this change (for audit trail)';

COMMENT ON COLUMN medicine_stock_log.new_quantity IS
'Stock quantity after this change (for audit trail)';

-- Step 6: Create a function to safely update stock with row-level locking
CREATE OR REPLACE FUNCTION update_medicine_stock_safe(
    p_medicine_id INTEGER,
    p_change_amount INTEGER,
    p_reason VARCHAR(255),
    p_prescription_id INTEGER DEFAULT NULL,
    p_performed_by VARCHAR(100) DEFAULT NULL,
    p_expected_version INTEGER DEFAULT NULL
) RETURNS TABLE(
    success BOOLEAN,
    new_stock INTEGER,
    new_version INTEGER,
    error_message TEXT
) AS $$
DECLARE
    v_current_stock INTEGER;
    v_new_stock INTEGER;
    v_current_version INTEGER;
    v_new_version INTEGER;
BEGIN
    -- Lock the row for update (prevents concurrent modifications)
    SELECT stock_quantity, version
    INTO v_current_stock, v_current_version
    FROM medicines
    WHERE medicine_id = p_medicine_id
    FOR UPDATE;  -- This creates a row-level lock

    -- Check if medicine exists
    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 0, 0, 'Medicine not found';
        RETURN;
    END IF;

    -- If version is provided, check for optimistic locking
    IF p_expected_version IS NOT NULL AND v_current_version != p_expected_version THEN
        RETURN QUERY SELECT FALSE, 0, 0,
            'Stock was modified by another user. Please refresh and try again.';
        RETURN;
    END IF;

    -- Calculate new stock
    v_new_stock := v_current_stock + p_change_amount;

    -- Check if new stock would be negative
    IF v_new_stock < 0 THEN
        RETURN QUERY SELECT FALSE, 0, 0,
            'Insufficient stock. Available: ' || v_current_stock || ', Required: ' || ABS(p_change_amount);
        RETURN;
    END IF;

    -- Update stock and increment version
    v_new_version := v_current_version + 1;

    UPDATE medicines
    SET stock_quantity = v_new_stock,
        version = v_new_version,
        updated_at = CURRENT_TIMESTAMP
    WHERE medicine_id = p_medicine_id;

    -- Log the change with before/after quantities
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
        p_change_amount,
        p_reason,
        p_prescription_id,
        p_performed_by,
        v_current_stock,
        v_new_stock
    );

    -- Return success with new values
    RETURN QUERY SELECT TRUE, v_new_stock, v_new_version, NULL::TEXT;
END;
$$ LANGUAGE plpgsql;

-- Step 7: Create a view for current stock with latest log entry
CREATE OR REPLACE VIEW medicine_stock_current AS
SELECT
    m.medicine_id,
    m.medicine_name,
    m.stock_quantity AS current_stock,
    m.version,
    m.updated_at AS last_updated,
    msl.log_id AS last_log_id,
    msl.change_amount AS last_change,
    msl.reason AS last_change_reason,
    msl.performed_by AS last_changed_by,
    msl.created_at AS last_change_time
FROM medicines m
LEFT JOIN LATERAL (
    SELECT * FROM medicine_stock_log
    WHERE medicine_id = m.medicine_id
    ORDER BY created_at DESC
    LIMIT 1
) msl ON TRUE
ORDER BY m.medicine_name;

-- Step 8: Create a view for stock history with running totals
CREATE OR REPLACE VIEW medicine_stock_history AS
SELECT
    msl.log_id,
    msl.medicine_id,
    m.medicine_name,
    msl.change_amount,
    msl.previous_quantity,
    msl.new_quantity,
    msl.reason,
    msl.prescription_id,
    msl.performed_by,
    msl.created_at,
    -- Running total (in case previous_quantity is null for old records)
    SUM(msl.change_amount) OVER (
        PARTITION BY msl.medicine_id
        ORDER BY msl.created_at
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM medicine_stock_log msl
JOIN medicines m ON msl.medicine_id = m.medicine_id
ORDER BY msl.medicine_id, msl.created_at DESC;

-- Step 9: Add comments for documentation
COMMENT ON COLUMN medicines.version IS
'Version number for optimistic locking. Incremented on each stock update.';

COMMENT ON FUNCTION update_medicine_stock_safe IS
'Safely updates medicine stock with row-level locking and version checking.
Prevents race conditions when multiple users access stock simultaneously.';

-- Step 10: Create trigger to prevent direct updates (force use of function)
-- Note: This is optional but recommended for strict enforcement
CREATE OR REPLACE FUNCTION prevent_direct_stock_update()
RETURNS TRIGGER AS $$
BEGIN
    -- Allow updates from the safe function (it runs with elevated privileges)
    -- Block direct updates from application code
    IF current_setting('application_name', TRUE) != 'safe_stock_update' THEN
        RAISE EXCEPTION 'Direct stock updates not allowed. Use update_medicine_stock_safe() function.';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Uncomment the following to enforce strict usage of the safe function
-- CREATE TRIGGER trg_prevent_direct_stock_update
-- BEFORE UPDATE OF stock_quantity ON medicines
-- FOR EACH ROW
-- EXECUTE FUNCTION prevent_direct_stock_update();

-- ============================================================================
-- Usage Examples
-- ============================================================================
/*

-- Example 1: Deduct stock (dispensing medicine)
SELECT * FROM update_medicine_stock_safe(
    p_medicine_id := 1,
    p_change_amount := -5,  -- negative for deduction
    p_reason := 'Dispensed for prescription #123',
    p_prescription_id := 123,
    p_performed_by := 'pharmacist_jane'
);

-- Example 2: Add stock (receiving new inventory)
SELECT * FROM update_medicine_stock_safe(
    p_medicine_id := 1,
    p_change_amount := 100,  -- positive for addition
    p_reason := 'New stock received',
    p_performed_by := 'admin_john'
);

-- Example 3: Deduct with optimistic locking (prevent race conditions)
-- First, get current version
SELECT medicine_id, stock_quantity, version FROM medicines WHERE medicine_id = 1;
-- Returns: version = 5, stock = 20

-- Then, update with expected version
SELECT * FROM update_medicine_stock_safe(
    p_medicine_id := 1,
    p_change_amount := -10,
    p_reason := 'Dispensed',
    p_expected_version := 5  -- Will fail if version changed
);

-- Example 4: View current stock status
SELECT * FROM medicine_stock_current WHERE medicine_id = 1;

-- Example 5: View full history of a medicine
SELECT * FROM medicine_stock_history WHERE medicine_id = 1;

-- Example 6: Check for concurrent modification attempts
-- Run this in two terminals simultaneously to see protection in action:
-- Terminal 1:
BEGIN;
SELECT * FROM update_medicine_stock_safe(1, -5, 'Test 1', NULL, 'user1');
-- Wait 10 seconds before committing
COMMIT;

-- Terminal 2 (while Terminal 1 is waiting):
BEGIN;
SELECT * FROM update_medicine_stock_safe(1, -3, 'Test 2', NULL, 'user2');
-- This will wait for Terminal 1 to commit due to row lock
COMMIT;
*/

-- ============================================================================
-- Verification Queries
-- ============================================================================

-- Check if version column was added
SELECT column_name, data_type, column_default
FROM information_schema.columns
WHERE table_name = 'medicines' AND column_name = 'version';

-- Check if constraint was added
SELECT constraint_name, check_clause
FROM information_schema.check_constraints
WHERE constraint_name = 'medicines_stock_check';

-- Check if new columns were added to stock log
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'medicine_stock_log'
  AND column_name IN ('previous_quantity', 'new_quantity');

-- Check if function exists
SELECT routine_name, routine_type
FROM information_schema.routines
WHERE routine_name = 'update_medicine_stock_safe';

-- Check if views exist
SELECT table_name, table_type
FROM information_schema.tables
WHERE table_name IN ('medicine_stock_current', 'medicine_stock_history');

COMMIT;
