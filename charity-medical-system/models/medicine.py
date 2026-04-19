"""
Medicine model and database operations
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Medicine:
    """Medicine model class"""

    @staticmethod
    def get_all(active_only=True):
        """
        Get all medicines

        Args:
            active_only: If True, only return medicines with stock > 0

        Returns:
            List of medicines
        """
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
    def search(search_term):
        """Search medicines by name"""
        query = """
            SELECT * FROM medicines
            WHERE medicine_name ILIKE %s
            ORDER BY medicine_name ASC
            LIMIT 20
        """
        search_pattern = f"%{search_term}%"
        return execute_query(query, (search_pattern,))

    @staticmethod
    def update_stock(medicine_id, new_quantity):
        """
        Update medicine stock quantity

        Args:
            medicine_id: Medicine ID
            new_quantity: New stock quantity

        Returns:
            Number of rows affected
        """
        query = "UPDATE medicines SET stock_quantity = %s WHERE medicine_id = %s"
        return execute_query(query, (new_quantity, medicine_id), fetch=False)

    @staticmethod
    def add_stock(medicine_id, quantity, reason, performed_by, cursor=None):
        """
        Add to medicine stock and log the change

        Args:
            medicine_id: Medicine ID
            quantity: Quantity to add
            reason: Reason for stock change
            performed_by: Who performed the change
            cursor: Optional database cursor for transaction
        """
        use_external_cursor = cursor is not None

        try:
            if not use_external_cursor:
                from models.database import get_db_connection, close_db_connection
                conn = get_db_connection()
                cursor = conn.cursor()

            # Update stock
            cursor.execute(
                "UPDATE medicines SET stock_quantity = stock_quantity + %s WHERE medicine_id = %s",
                (quantity, medicine_id)
            )

            # Log the change
            cursor.execute(
                """
                INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by)
                VALUES (%s, %s, %s, %s)
                """,
                (medicine_id, quantity, reason, performed_by)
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
    def deduct_stock(medicine_id, quantity, prescription_id=None, performed_by=None, cursor=None):
        """
        Deduct from medicine stock and log the change

        Args:
            medicine_id: Medicine ID
            quantity: Quantity to deduct
            prescription_id: Optional prescription ID for tracking
            performed_by: Who performed the change
            cursor: Optional database cursor for transaction
        """
        use_external_cursor = cursor is not None

        try:
            if not use_external_cursor:
                from models.database import get_db_connection, close_db_connection
                conn = get_db_connection()
                cursor = conn.cursor()

            # Check if sufficient stock
            cursor.execute("SELECT stock_quantity FROM medicines WHERE medicine_id = %s", (medicine_id,))
            result = cursor.fetchone()

            if not result:
                raise ValueError(f"Medicine ID {medicine_id} not found")

            current_stock = result['stock_quantity']
            if current_stock < quantity:
                raise ValueError(f"Insufficient stock. Available: {current_stock}, Required: {quantity}")

            # Update stock
            cursor.execute(
                "UPDATE medicines SET stock_quantity = stock_quantity - %s WHERE medicine_id = %s",
                (quantity, medicine_id)
            )

            # Log the change
            reason = f"Dispensed for prescription #{prescription_id}" if prescription_id else "Stock deduction"
            cursor.execute(
                """
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, prescription_id, performed_by)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (medicine_id, -quantity, reason, prescription_id, performed_by)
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
    def get_low_stock(threshold=100):
        """Get medicines with stock below threshold"""
        query = """
            SELECT * FROM medicines
            WHERE stock_quantity < %s
            ORDER BY stock_quantity ASC
        """
        return execute_query(query, (threshold,))

    @staticmethod
    def get_stock_log(medicine_id=None, limit=50):
        """
        Get stock change log

        Args:
            medicine_id: Optional filter by medicine ID
            limit: Maximum number of records to return

        Returns:
            List of stock log entries
        """
        if medicine_id:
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
    def create(patient_id, room_id, findings, technician_notes=None, image_url=None):
        """Create ultrasound result"""
        query = """
            INSERT INTO ultrasound_results (patient_id, room_id, findings, technician_notes, image_url)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING result_id
        """
        result = execute_query(query, (patient_id, room_id, findings, technician_notes, image_url), fetch_one=True)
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
    def get_count_today():
        """Get count of ultrasounds completed today"""
        query = """
            SELECT COUNT(*) as count
            FROM ultrasound_results
            WHERE DATE(performed_at) = CURRENT_DATE
        """
        result = execute_query(query, fetch_one=True)
        return result['count'] if result else 0
