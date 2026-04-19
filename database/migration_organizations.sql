-- ============================================================================
-- Organization & Medicine Cabinet Migration
-- Run this in pgAdmin4 Query Tool (copy-paste, then press F5)
--
-- SAFE TO RUN: Only ADDS tables and columns. Nothing is deleted.
-- ============================================================================

-- ============================================================================
-- STEP 1: Create organizations table
-- ============================================================================

CREATE TABLE IF NOT EXISTS organizations (
    org_id SERIAL PRIMARY KEY,
    org_name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    contact_person VARCHAR(255),
    contact_phone VARCHAR(50),
    contact_email VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Auto-update timestamp trigger
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'update_organizations_updated_at') THEN
        CREATE TRIGGER update_organizations_updated_at
            BEFORE UPDATE ON organizations
            FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    END IF;
END $$;


-- ============================================================================
-- STEP 2: Create org_medicines table (the org's persistent cabinet)
-- ============================================================================

CREATE TABLE IF NOT EXISTS org_medicines (
    id SERIAL PRIMARY KEY,
    org_id INTEGER NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
    medicine_id INTEGER NOT NULL REFERENCES medicines(medicine_id) ON DELETE CASCADE,
    stock_quantity INTEGER DEFAULT 0 CHECK (stock_quantity >= 0),
    reserved_quantity INTEGER DEFAULT 0 CHECK (reserved_quantity >= 0),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(org_id, medicine_id)
);

CREATE INDEX IF NOT EXISTS idx_org_medicines_org ON org_medicines(org_id);
CREATE INDEX IF NOT EXISTS idx_org_medicines_medicine ON org_medicines(medicine_id);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'update_org_medicines_updated_at') THEN
        CREATE TRIGGER update_org_medicines_updated_at
            BEFORE UPDATE ON org_medicines
            FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
    END IF;
END $$;


-- ============================================================================
-- STEP 3: Link events to organizations (1 org per event)
-- ============================================================================

ALTER TABLE event_configuration
    ADD COLUMN IF NOT EXISTS org_id INTEGER REFERENCES organizations(org_id);

CREATE INDEX IF NOT EXISTS idx_event_configuration_org ON event_configuration(org_id);


-- ============================================================================
-- STEP 4: Add org_id to medicine_stock_log for tracking
-- ============================================================================

ALTER TABLE medicine_stock_log
    ADD COLUMN IF NOT EXISTS org_id INTEGER REFERENCES organizations(org_id);

CREATE INDEX IF NOT EXISTS idx_medicine_stock_log_org ON medicine_stock_log(org_id);


-- ============================================================================
-- STEP 5: Link users to organizations (org managers)
-- ============================================================================

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS org_id INTEGER REFERENCES organizations(org_id);

-- Update role constraint to include org_manager
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN
    ('admin', 'doctor', 'pharmacist', 'receptionist', 'ultrasound_tech',
     'manager', 'blood_test_tech', 'org_manager'));


-- ============================================================================
-- DONE!
-- ============================================================================

DO $$
BEGIN
    RAISE NOTICE '==========================================';
    RAISE NOTICE 'Organization Migration Complete!';
    RAISE NOTICE '==========================================';
    RAISE NOTICE 'New tables:';
    RAISE NOTICE '  - organizations (org details)';
    RAISE NOTICE '  - org_medicines (org medicine cabinet)';
    RAISE NOTICE '';
    RAISE NOTICE 'Altered tables:';
    RAISE NOTICE '  - event_configuration (added org_id)';
    RAISE NOTICE '  - medicine_stock_log (added org_id)';
    RAISE NOTICE '  - users (added org_id, added org_manager role)';
    RAISE NOTICE '==========================================';
END $$;
