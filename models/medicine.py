"""
Medicine model and database operations
Updated for multi-event support: stock operations use event_medicines junction table
when event_id is provided, otherwise fall back to global medicines table.
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Medicine:
    """Medicine model class"""

    @staticmethod
    def get_all(active_only=True, event_id=None, org_id=None):
        """
        Get all medicines. Priority: org_id > event_id > global.

        Args:
            active_only: If True, only return medicines with stock > 0
            event_id: If provided, get stock from event_medicines junction table
            org_id: If provided, get stock from org_medicines (org's cabinet)

        Returns:
            List of medicines
        """
        if org_id:
            stock_filter = "AND om.stock_quantity > 0" if active_only else ""
            query = f"""
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       m.expiry_date, om.stock_quantity, om.reserved_quantity,
                       (om.stock_quantity - om.reserved_quantity) as available_quantity
                FROM org_medicines om
                JOIN medicines m ON om.medicine_id = m.medicine_id
                WHERE om.org_id = %s AND om.is_active = TRUE {stock_filter}
                ORDER BY m.medicine_name ASC
            """
            return execute_query(query, (org_id,))
        elif event_id:
            stock_filter = "AND em.stock_quantity > 0" if active_only else ""
            query = f"""
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       m.expiry_date, em.stock_quantity, em.reserved_quantity,
                       (em.stock_quantity - em.reserved_quantity) as available_quantity
                FROM event_medicines em
                JOIN medicines m ON em.medicine_id = m.medicine_id
                WHERE em.event_id = %s AND em.is_active = TRUE {stock_filter}
                ORDER BY m.medicine_name ASC
            """
            return execute_query(query, (event_id,))
        else:
            if active_only:
                query = """
                    SELECT * FROM medicines
                    WHERE stock_quantity > 0
                    ORDER BY medicine_name ASC
                """
            else:
                query = "SELECT * FROM medicines ORDER BY medicine_name ASC"
            return execute_query(query)

    @staticmethod
    def get_by_id(medicine_id):
        """Get medicine by ID"""
        query = "SELECT * FROM medicines WHERE medicine_id = %s"
        return execute_query(query, (medicine_id,), fetch_one=True)

    @staticmethod
    def get_event_stock(medicine_id, event_id):
        """Get medicine stock for a specific event"""
        query = """
            SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                   m.expiry_date, em.stock_quantity, em.reserved_quantity,
                   (em.stock_quantity - em.reserved_quantity) as available_quantity
            FROM event_medicines em
            JOIN medicines m ON em.medicine_id = m.medicine_id
            WHERE em.medicine_id = %s AND em.event_id = %s
        """
        return execute_query(query, (medicine_id, event_id), fetch_one=True)

    @staticmethod
    def search(search_term, event_id=None, org_id=None):
        """Search medicines by name. Priority: org_id > event_id > global."""
        search_pattern = f"%{search_term}%"
        if org_id:
            query = """
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       m.expiry_date, om.stock_quantity, om.reserved_quantity,
                       (om.stock_quantity - om.reserved_quantity) as available_quantity
                FROM org_medicines om
                JOIN medicines m ON om.medicine_id = m.medicine_id
                WHERE m.medicine_name ILIKE %s
                  AND om.org_id = %s AND om.is_active = TRUE
                ORDER BY m.medicine_name ASC
                LIMIT 20
            """
            return execute_query(query, (search_pattern, org_id))
        elif event_id:
            query = """
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       m.expiry_date, em.stock_quantity, em.reserved_quantity,
                       (em.stock_quantity - em.reserved_quantity) as available_quantity
                FROM event_medicines em
                JOIN medicines m ON em.medicine_id = m.medicine_id
                WHERE m.medicine_name ILIKE %s
                  AND em.event_id = %s AND em.is_active = TRUE
                ORDER BY m.medicine_name ASC
                LIMIT 20
            """
            return execute_query(query, (search_pattern, event_id))
        else:
            query = """
                SELECT * FROM medicines
                WHERE medicine_name ILIKE %s
                ORDER BY medicine_name ASC
                LIMIT 20
            """
            return execute_query(query, (search_pattern,))

    @staticmethod
    def update_stock(medicine_id, new_quantity):
        """Update medicine stock quantity (global)"""
        query = "UPDATE medicines SET stock_quantity = %s WHERE medicine_id = %s"
        return execute_query(query, (new_quantity, medicine_id), fetch=False)

    @staticmethod
    def add_stock(medicine_id, quantity, reason, performed_by, cursor=None, event_id=None, org_id=None):
        """
        Add to medicine stock and log the change.
        Priority: org_id > event_id > global medicines.
        """
        use_external_cursor = cursor is not None

        try:
            if not use_external_cursor:
                from models.database import get_db_connection, close_db_connection
                conn = get_db_connection()
                cursor = conn.cursor()

            if org_id:
                cursor.execute(
                    "UPDATE org_medicines SET stock_quantity = stock_quantity + %s WHERE medicine_id = %s AND org_id = %s",
                    (quantity, medicine_id, org_id)
                )
            elif event_id:
                cursor.execute(
                    "UPDATE event_medicines SET stock_quantity = stock_quantity + %s WHERE medicine_id = %s AND event_id = %s",
                    (quantity, medicine_id, event_id)
                )
            else:
                cursor.execute(
                    "UPDATE medicines SET stock_quantity = stock_quantity + %s WHERE medicine_id = %s",
                    (quantity, medicine_id)
                )

            # Log the change
            cursor.execute(
                """
                INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by, event_id, org_id)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (medicine_id, quantity, reason, performed_by, event_id, org_id)
            )

            if not use_external_cursor:
                conn.commit()
                cursor.close()
                close_db_connection(conn)

        except Exception as e:
            if not use_external_cursor and conn:
                conn.rollback()
            logger.error(f"Error adding stock: {e}")
            raise

    @staticmethod
    def deduct_stock(medicine_id, quantity, prescription_id=None, performed_by=None,
                     cursor=None, event_id=None, org_id=None):
        """
        Deduct from medicine stock and log the change.
        Priority: org_id > event_id > global medicines.
        """
        use_external_cursor = cursor is not None

        try:
            if not use_external_cursor:
                from models.database import get_db_connection, close_db_connection
                conn = get_db_connection()
                cursor = conn.cursor()

            if org_id:
                cursor.execute(
                    "SELECT stock_quantity FROM org_medicines WHERE medicine_id = %s AND org_id = %s",
                    (medicine_id, org_id)
                )
            elif event_id:
                cursor.execute(
                    "SELECT stock_quantity FROM event_medicines WHERE medicine_id = %s AND event_id = %s",
                    (medicine_id, event_id)
                )
            else:
                cursor.execute("SELECT stock_quantity FROM medicines WHERE medicine_id = %s", (medicine_id,))

            result = cursor.fetchone()

            if not result:
                raise ValueError(f"Medicine ID {medicine_id} not found")

            current_stock = result['stock_quantity']
            if current_stock < quantity:
                raise ValueError(f"Insufficient stock. Available: {current_stock}, Required: {quantity}")

            if org_id:
                cursor.execute(
                    "UPDATE org_medicines SET stock_quantity = stock_quantity - %s WHERE medicine_id = %s AND org_id = %s",
                    (quantity, medicine_id, org_id)
                )
            elif event_id:
                cursor.execute(
                    "UPDATE event_medicines SET stock_quantity = stock_quantity - %s WHERE medicine_id = %s AND event_id = %s",
                    (quantity, medicine_id, event_id)
                )
            else:
                cursor.execute(
                    "UPDATE medicines SET stock_quantity = stock_quantity - %s WHERE medicine_id = %s",
                    (quantity, medicine_id)
                )

            # Log the change
            reason = f"Dispensed for prescription #{prescription_id}" if prescription_id else "Stock deduction"
            cursor.execute(
                """
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, prescription_id, performed_by, event_id, org_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (medicine_id, -quantity, reason, prescription_id, performed_by, event_id, org_id)
            )

            if not use_external_cursor:
                conn.commit()
                cursor.close()
                close_db_connection(conn)

        except Exception as e:
            if not use_external_cursor and conn:
                conn.rollback()
            logger.error(f"Error deducting stock: {e}")
            raise

    @staticmethod
    def get_low_stock(threshold=100, event_id=None, org_id=None):
        """Get medicines with stock below threshold. Priority: org_id > event_id > global."""
        if org_id:
            query = """
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       om.stock_quantity
                FROM org_medicines om
                JOIN medicines m ON om.medicine_id = m.medicine_id
                WHERE om.org_id = %s AND om.stock_quantity < %s AND om.is_active = TRUE
                ORDER BY om.stock_quantity ASC
            """
            return execute_query(query, (org_id, threshold))
        elif event_id:
            query = """
                SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                       em.stock_quantity
                FROM event_medicines em
                JOIN medicines m ON em.medicine_id = m.medicine_id
                WHERE em.event_id = %s AND em.stock_quantity < %s AND em.is_active = TRUE
                ORDER BY em.stock_quantity ASC
            """
            return execute_query(query, (event_id, threshold))
        else:
            query = """
                SELECT * FROM medicines
                WHERE stock_quantity < %s
                ORDER BY stock_quantity ASC
            """
            return execute_query(query, (threshold,))

    @staticmethod
    def get_stock_log(medicine_id=None, limit=50, event_id=None):
        """Get stock change log"""
        if medicine_id:
            if event_id:
                query = """
                    SELECT sl.*, m.medicine_name
                    FROM medicine_stock_log sl
                    JOIN medicines m ON sl.medicine_id = m.medicine_id
                    WHERE sl.medicine_id = %s AND sl.event_id = %s
                    ORDER BY sl.created_at DESC
                    LIMIT %s
                """
                return execute_query(query, (medicine_id, event_id, limit))
            else:
                query = """
                    SELECT sl.*, m.medicine_name
                    FROM medicine_stock_log sl
                    JOIN medicines m ON sl.medicine_id = m.medicine_id
                    WHERE sl.medicine_id = %s
                    ORDER BY sl.created_at DESC
                    LIMIT %s
                """
                return execute_query(query, (medicine_id, limit))
        else:
            if event_id:
                query = """
                    SELECT sl.*, m.medicine_name
                    FROM medicine_stock_log sl
                    JOIN medicines m ON sl.medicine_id = m.medicine_id
                    WHERE sl.event_id = %s
                    ORDER BY sl.created_at DESC
                    LIMIT %s
                """
                return execute_query(query, (event_id, limit))
            else:
                query = """
                    SELECT sl.*, m.medicine_name
                    FROM medicine_stock_log sl
                    JOIN medicines m ON sl.medicine_id = m.medicine_id
                    ORDER BY sl.created_at DESC
                    LIMIT %s
                """
                return execute_query(query, (limit,))


class UltrasoundResult:
    """Ultrasound result model"""

    @staticmethod
    def create(patient_id, room_id, findings, technician_notes=None, image_url=None, event_id=None):
        """Create ultrasound result"""
        query = """
            INSERT INTO ultrasound_results (patient_id, room_id, findings, technician_notes, image_url, event_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING result_id
        """
        result = execute_query(query, (patient_id, room_id, findings, technician_notes, image_url, event_id),
                               fetch_one=True)
        return result['result_id'] if result else None

    @staticmethod
    def update(result_id, findings, technician_notes=None, image_url=None):
        """Update ultrasound result"""
        query = """
            UPDATE ultrasound_results
            SET findings = %s, technician_notes = %s, image_url = %s
            WHERE result_id = %s
        """
        execute_query(query, (findings, technician_notes, image_url, result_id), fetch=False)

    @staticmethod
    def get_by_patient(patient_id):
        """Get ultrasound results for a patient"""
        query = """
            SELECT ur.*, r.room_number, r.location
            FROM ultrasound_results ur
            LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
            WHERE ur.patient_id = %s
            ORDER BY ur.performed_at DESC
        """
        return execute_query(query, (patient_id,))

    @staticmethod
    def get_latest_by_patient(patient_id):
        """Get latest ultrasound result for a patient"""
        query = """
            SELECT ur.*, r.room_number, r.location
            FROM ultrasound_results ur
            LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
            WHERE ur.patient_id = %s
            ORDER BY ur.performed_at DESC
            LIMIT 1
        """
        return execute_query(query, (patient_id,), fetch_one=True)

    @staticmethod
    def get_count_today(event_id=None):
        """Get count of ultrasounds completed today or for an event"""
        if event_id:
            query = """
                SELECT COUNT(*) as count
                FROM ultrasound_results
                WHERE event_id = %s
            """
            result = execute_query(query, (event_id,), fetch_one=True)
        else:
            query = """
                SELECT COUNT(*) as count
                FROM ultrasound_results
                WHERE DATE(performed_at) = CURRENT_DATE
            """
            result = execute_query(query, fetch_one=True)
        return result['count'] if result else 0
