"""
Organization model and database operations

Organizations are sponsoring groups (Red Cross, Lions Club) that own
persistent medicine cabinets. Each event belongs to one organization.
The org's cabinet is used directly during events.
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Organization:
    """Organization model class"""

    @staticmethod
    def create(org_name, description=None, contact_person=None, contact_phone=None, contact_email=None):
        """Create a new organization"""
        query = """
            INSERT INTO organizations (org_name, description, contact_person, contact_phone, contact_email)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING org_id
        """
        result = execute_query(
            query,
            (org_name, description, contact_person, contact_phone, contact_email),
            fetch_one=True
        )
        if result:
            logger.info(f"Created organization: {org_name} (ID: {result['org_id']})")
            return result['org_id']
        return None

    @staticmethod
    def get_all(active_only=True):
        """Get all organizations with medicine count"""
        if active_only:
            query = """
                SELECT o.*,
                       (SELECT COUNT(*) FROM org_medicines om
                        WHERE om.org_id = o.org_id AND om.is_active = TRUE) as medicine_count,
                       (SELECT COALESCE(SUM(om.stock_quantity), 0) FROM org_medicines om
                        WHERE om.org_id = o.org_id AND om.is_active = TRUE) as total_stock
                FROM organizations o
                WHERE o.is_active = TRUE
                ORDER BY o.org_name
            """
        else:
            query = """
                SELECT o.*,
                       (SELECT COUNT(*) FROM org_medicines om
                        WHERE om.org_id = o.org_id AND om.is_active = TRUE) as medicine_count,
                       (SELECT COALESCE(SUM(om.stock_quantity), 0) FROM org_medicines om
                        WHERE om.org_id = o.org_id AND om.is_active = TRUE) as total_stock
                FROM organizations o
                ORDER BY o.org_name
            """
        return execute_query(query)

    @staticmethod
    def get_by_id(org_id):
        """Get organization by ID"""
        query = "SELECT * FROM organizations WHERE org_id = %s"
        return execute_query(query, (org_id,), fetch_one=True)

    @staticmethod
    def update(org_id, **fields):
        """Update organization details"""
        allowed = ['org_name', 'description', 'contact_person', 'contact_phone', 'contact_email', 'is_active']
        updates = []
        values = []
        for key, val in fields.items():
            if key in allowed:
                updates.append(f"{key} = %s")
                values.append(val)

        if not updates:
            return False

        values.append(org_id)
        query = f"UPDATE organizations SET {', '.join(updates)} WHERE org_id = %s"
        execute_query(query, tuple(values), fetch=False)
        return True

    # =========================================================================
    # Medicine Cabinet Operations
    # =========================================================================

    @staticmethod
    def get_cabinet(org_id, active_only=True):
        """
        Get the org's medicine cabinet with stock info.

        Returns list of medicines with:
        - medicine details (name, unit, etc.)
        - stock_quantity (total in cabinet)
        - reserved_quantity (reserved for active prescriptions)
        - available_quantity (stock - reserved)
        """
        where_active = "AND om.is_active = TRUE" if active_only else ""
        query = f"""
            SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                   m.expiry_date, om.stock_quantity, om.reserved_quantity,
                   (om.stock_quantity - om.reserved_quantity) as available_quantity,
                   om.is_active, om.id as org_medicine_id
            FROM org_medicines om
            JOIN medicines m ON om.medicine_id = m.medicine_id
            WHERE om.org_id = %s {where_active}
            ORDER BY m.medicine_name ASC
        """
        return execute_query(query, (org_id,))

    @staticmethod
    def add_medicine(org_id, medicine_id, stock_quantity=0):
        """Add a medicine to the org's cabinet (or update if exists)"""
        query = """
            INSERT INTO org_medicines (org_id, medicine_id, stock_quantity, is_active)
            VALUES (%s, %s, %s, TRUE)
            ON CONFLICT (org_id, medicine_id)
            DO UPDATE SET stock_quantity = org_medicines.stock_quantity + EXCLUDED.stock_quantity,
                         is_active = TRUE
            RETURNING id
        """
        result = execute_query(query, (org_id, medicine_id, stock_quantity), fetch_one=True)
        return result['id'] if result else None

    @staticmethod
    def add_medicines_bulk(org_id, medicines):
        """
        Add multiple medicines to org cabinet.

        Args:
            org_id: Organization ID
            medicines: List of dicts with medicine_id and stock_quantity
        """
        for med in medicines:
            Organization.add_medicine(org_id, med['medicine_id'], med.get('stock_quantity', 0))

    @staticmethod
    def update_stock(org_id, medicine_id, change_amount, reason, performed_by):
        """
        Adjust stock for a medicine in the org's cabinet.
        Positive change_amount = refill, negative = removal.
        """
        conn = None
        try:
            from models.database import get_db_connection, close_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()

            # Update stock
            cursor.execute("""
                UPDATE org_medicines
                SET stock_quantity = stock_quantity + %s
                WHERE org_id = %s AND medicine_id = %s
                RETURNING stock_quantity
            """, (change_amount, org_id, medicine_id))

            result = cursor.fetchone()
            if not result:
                raise ValueError(f"Medicine {medicine_id} not found in org {org_id} cabinet")

            # Log the change
            cursor.execute("""
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, performed_by, org_id)
                VALUES (%s, %s, %s, %s, %s)
            """, (medicine_id, change_amount, reason, performed_by, org_id))

            conn.commit()
            cursor.close()
            close_db_connection(conn)

            return result['stock_quantity']

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error updating org stock: {e}")
            raise

    @staticmethod
    def set_stock(org_id, medicine_id, new_quantity, reason, performed_by):
        """Set absolute stock quantity for a medicine in the org's cabinet."""
        conn = None
        try:
            from models.database import get_db_connection, close_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()

            # Get current stock for logging
            cursor.execute("""
                SELECT stock_quantity FROM org_medicines
                WHERE org_id = %s AND medicine_id = %s
            """, (org_id, medicine_id))
            current = cursor.fetchone()
            old_qty = current['stock_quantity'] if current else 0
            change = new_quantity - old_qty

            # Update stock
            cursor.execute("""
                UPDATE org_medicines SET stock_quantity = %s
                WHERE org_id = %s AND medicine_id = %s
            """, (new_quantity, org_id, medicine_id))

            # Log
            cursor.execute("""
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, performed_by, org_id,
                 previous_quantity, new_quantity)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (medicine_id, change, reason, performed_by, org_id, old_qty, new_quantity))

            conn.commit()
            cursor.close()
            close_db_connection(conn)

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error setting org stock: {e}")
            raise

    @staticmethod
    def get_stock_log(org_id, limit=50):
        """Get stock change log for an organization's cabinet"""
        query = """
            SELECT sl.*, m.medicine_name
            FROM medicine_stock_log sl
            JOIN medicines m ON sl.medicine_id = m.medicine_id
            WHERE sl.org_id = %s
            ORDER BY sl.created_at DESC
            LIMIT %s
        """
        return execute_query(query, (org_id, limit))

    @staticmethod
    def remove_medicine(org_id, medicine_id):
        """Soft-remove a medicine from org cabinet (set is_active = FALSE)"""
        query = """
            UPDATE org_medicines SET is_active = FALSE
            WHERE org_id = %s AND medicine_id = %s
        """
        execute_query(query, (org_id, medicine_id), fetch=False)
