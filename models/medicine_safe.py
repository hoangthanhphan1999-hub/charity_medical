"""
Medicine model with safe concurrency control
This module provides thread-safe medicine stock operations
"""
from models.database import execute_query, get_db_connection, close_db_connection
import logging

logger = logging.getLogger(__name__)


class MedicineSafe:
    """
    Thread-safe medicine operations using database-level locking

    This class uses PostgreSQL's row-level locking (SELECT FOR UPDATE)
    and optimistic locking (version numbers) to prevent race conditions
    when multiple pharmacists access stock simultaneously.
    """

    @staticmethod
    def update_stock_safe(medicine_id, change_amount, reason,
                          prescription_id=None, performed_by=None,
                          expected_version=None):
        """
        Safely update medicine stock with concurrency control

        This method uses a PostgreSQL function with row-level locking
        to prevent race conditions. It's safe for concurrent access.

        Args:
            medicine_id: Medicine ID
            change_amount: Amount to change (negative for deduction, positive for addition)
            reason: Reason for the change
            prescription_id: Optional prescription ID
            performed_by: Username of person making the change
            expected_version: Optional version number for optimistic locking

        Returns:
            dict with keys:
                - success (bool): Whether operation succeeded
                - new_stock (int): New stock quantity
                - new_version (int): New version number
                - error_message (str): Error message if failed

        Raises:
            Exception: On database errors

        Example:
            # Deduct stock for prescription
            result = MedicineSafe.update_stock_safe(
                medicine_id=1,
                change_amount=-5,
                reason='Dispensed for prescription',
                prescription_id=123,
                performed_by='pharmacist_jane'
            )

            if result['success']:
                print(f"Success! New stock: {result['new_stock']}")
            else:
                print(f"Failed: {result['error_message']}")
        """
        query = """
            SELECT * FROM update_medicine_stock_safe(
                p_medicine_id := %s,
                p_change_amount := %s,
                p_reason := %s,
                p_prescription_id := %s,
                p_performed_by := %s,
                p_expected_version := %s
            )
        """

        try:
            result = execute_query(
                query,
                (medicine_id, change_amount, reason, prescription_id,
                 performed_by, expected_version),
                fetch_one=True
            )

            return {
                'success': result['success'],
                'new_stock': result['new_stock'],
                'new_version': result['new_version'],
                'error_message': result['error_message']
            }

        except Exception as e:
            logger.error(f"Error in update_stock_safe: {e}")
            return {
                'success': False,
                'new_stock': 0,
                'new_version': 0,
                'error_message': str(e)
            }

    @staticmethod
    def deduct_stock_safe(medicine_id, quantity, prescription_id=None,
                         performed_by=None, expected_version=None):
        """
        Safely deduct stock (wrapper for update_stock_safe)

        Args:
            medicine_id: Medicine ID
            quantity: Quantity to deduct (positive number)
            prescription_id: Optional prescription ID
            performed_by: Username of person making the change
            expected_version: Optional version for optimistic locking

        Returns:
            dict: Same as update_stock_safe
        """
        reason = f"Dispensed for prescription #{prescription_id}" if prescription_id else "Stock deduction"
        return MedicineSafe.update_stock_safe(
            medicine_id=medicine_id,
            change_amount=-quantity,  # Negative for deduction
            reason=reason,
            prescription_id=prescription_id,
            performed_by=performed_by,
            expected_version=expected_version
        )

    @staticmethod
    def add_stock_safe(medicine_id, quantity, reason, performed_by=None):
        """
        Safely add stock (wrapper for update_stock_safe)

        Args:
            medicine_id: Medicine ID
            quantity: Quantity to add (positive number)
            reason: Reason for adding stock
            performed_by: Username of person making the change

        Returns:
            dict: Same as update_stock_safe
        """
        return MedicineSafe.update_stock_safe(
            medicine_id=medicine_id,
            change_amount=quantity,  # Positive for addition
            reason=reason,
            prescription_id=None,
            performed_by=performed_by,
            expected_version=None
        )

    @staticmethod
    def get_current_stock(medicine_id):
        """
        Get current stock with version number (for optimistic locking)

        Args:
            medicine_id: Medicine ID

        Returns:
            dict with keys: medicine_id, stock_quantity, version, medicine_name
        """
        query = """
            SELECT medicine_id, medicine_name, stock_quantity, version, updated_at
            FROM medicines
            WHERE medicine_id = %s
        """
        return execute_query(query, (medicine_id,), fetch_one=True)

    @staticmethod
    def get_stock_with_last_change(medicine_id=None):
        """
        Get current stock with information about last change
        Uses the medicine_stock_current view

        Args:
            medicine_id: Optional filter by medicine ID

        Returns:
            Single medicine (if medicine_id provided) or list of all medicines
        """
        if medicine_id:
            query = "SELECT * FROM medicine_stock_current WHERE medicine_id = %s"
            return execute_query(query, (medicine_id,), fetch_one=True)
        else:
            query = "SELECT * FROM medicine_stock_current ORDER BY medicine_name"
            return execute_query(query)

    @staticmethod
    def get_stock_history(medicine_id, limit=50):
        """
        Get complete stock history for a medicine
        Uses the medicine_stock_history view

        Args:
            medicine_id: Medicine ID
            limit: Maximum number of records

        Returns:
            List of stock change records with running totals
        """
        query = """
            SELECT * FROM medicine_stock_history
            WHERE medicine_id = %s
            ORDER BY created_at DESC
            LIMIT %s
        """
        return execute_query(query, (medicine_id, limit))

    @staticmethod
    def get_all_stock_history(limit=100):
        """
        Get recent stock history for all medicines

        Args:
            limit: Maximum number of records

        Returns:
            List of recent stock changes across all medicines
        """
        query = """
            SELECT * FROM medicine_stock_history
            ORDER BY created_at DESC
            LIMIT %s
        """
        return execute_query(query, (limit,))

    @staticmethod
    def batch_deduct_stocks(items, prescription_id=None, performed_by=None):
        """
        Safely deduct multiple medicines in a single transaction
        All-or-nothing: if any item fails, entire transaction rolls back

        Args:
            items: List of dicts with keys: medicine_id, quantity, expected_version
            prescription_id: Optional prescription ID
            performed_by: Username of person making changes

        Returns:
            dict with keys:
                - success (bool): Whether all operations succeeded
                - results (list): List of individual results
                - error_message (str): Error message if failed

        Example:
            items = [
                {'medicine_id': 1, 'quantity': 5, 'expected_version': 10},
                {'medicine_id': 2, 'quantity': 3, 'expected_version': 7}
            ]
            result = MedicineSafe.batch_deduct_stocks(
                items=items,
                prescription_id=123,
                performed_by='pharmacist_jane'
            )
        """
        conn = None
        try:
            conn = get_db_connection()
            conn.autocommit = False  # Start transaction
            cursor = conn.cursor()

            results = []

            for item in items:
                medicine_id = item['medicine_id']
                quantity = item['quantity']
                expected_version = item.get('expected_version')

                # Use the safe update function
                cursor.execute("""
                    SELECT * FROM update_medicine_stock_safe(
                        p_medicine_id := %s,
                        p_change_amount := %s,
                        p_reason := %s,
                        p_prescription_id := %s,
                        p_performed_by := %s,
                        p_expected_version := %s
                    )
                """, (
                    medicine_id,
                    -quantity,
                    f"Dispensed for prescription #{prescription_id}" if prescription_id else "Batch deduction",
                    prescription_id,
                    performed_by,
                    expected_version
                ))

                result = cursor.fetchone()

                if not result['success']:
                    # Rollback on first failure
                    conn.rollback()
                    cursor.close()
                    close_db_connection(conn)

                    return {
                        'success': False,
                        'results': results,
                        'error_message': f"Failed on medicine {medicine_id}: {result['error_message']}"
                    }

                results.append({
                    'medicine_id': medicine_id,
                    'new_stock': result['new_stock'],
                    'new_version': result['new_version']
                })

            # All succeeded - commit transaction
            conn.commit()
            cursor.close()
            close_db_connection(conn)

            return {
                'success': True,
                'results': results,
                'error_message': None
            }

        except Exception as e:
            if conn:
                conn.rollback()
                close_db_connection(conn)

            logger.error(f"Error in batch_deduct_stocks: {e}")
            return {
                'success': False,
                'results': [],
                'error_message': str(e)
            }


# Backward compatibility: keep original Medicine class methods
# but add warnings to migrate to MedicineSafe
class Medicine:
    """
    Original Medicine class - kept for backward compatibility

    DEPRECATED: Use MedicineSafe instead for thread-safe operations
    """

    @staticmethod
    def get_all(active_only=True):
        """Get all medicines"""
        if active_only:
            query = "SELECT * FROM medicines WHERE stock_quantity > 0 ORDER BY medicine_name ASC"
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
    def deduct_stock(medicine_id, quantity, prescription_id=None, performed_by=None):
        """
        DEPRECATED: Use MedicineSafe.deduct_stock_safe() instead

        This method is NOT thread-safe and may cause race conditions.
        """
        logger.warning(
            "Medicine.deduct_stock() is deprecated and not thread-safe. "
            "Use MedicineSafe.deduct_stock_safe() instead."
        )
        return MedicineSafe.deduct_stock_safe(
            medicine_id, quantity, prescription_id, performed_by
        )

    @staticmethod
    def add_stock(medicine_id, quantity, reason, performed_by):
        """
        DEPRECATED: Use MedicineSafe.add_stock_safe() instead

        This method is NOT thread-safe and may cause race conditions.
        """
        logger.warning(
            "Medicine.add_stock() is deprecated and not thread-safe. "
            "Use MedicineSafe.add_stock_safe() instead."
        )
        return MedicineSafe.add_stock_safe(
            medicine_id, quantity, reason, performed_by
        )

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
        """Get stock change log - use MedicineSafe.get_stock_history() for better data"""
        if medicine_id:
            return MedicineSafe.get_stock_history(medicine_id, limit)
        else:
            return MedicineSafe.get_all_stock_history(limit)
