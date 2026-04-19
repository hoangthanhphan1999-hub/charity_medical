"""
Medicine Reservation System
Handles soft reservations for prescriptions with concurrent access control

Flow:
1. Doctor prescribes → Stock is RESERVED (not deducted)
2. Patient goes to pharmacy
3. Pharmacist dispenses → Reservation converted to actual deduction
4. If not picked up → Reservation expires/cancelled, stock released
"""
from models.database import execute_query, get_db_connection, close_db_connection
import logging

logger = logging.getLogger(__name__)


class MedicineReservation:
    """
    Medicine reservation system for handling doctor prescriptions
    and pharmacist dispensing with proper concurrency control.
    """

    # =========================================================================
    # DOCTOR INTERFACE - View available stock and create reservations
    # =========================================================================

    @staticmethod
    def get_available_for_doctors(search_term=None):
        """
        Get medicine list for doctors showing AVAILABLE quantity
        (excludes reserved stock)

        Args:
            search_term: Optional search filter

        Returns:
            List of medicines with available_quantity
        """
        if search_term:
            query = """
                SELECT * FROM medicine_for_doctors
                WHERE medicine_name ILIKE %s
                ORDER BY medicine_name
                LIMIT 50
            """
            return execute_query(query, (f"%{search_term}%",))
        else:
            query = "SELECT * FROM medicine_for_doctors ORDER BY medicine_name"
            return execute_query(query)

    @staticmethod
    def reserve_for_prescription(prescription_id, medicine_id, quantity, prescribed_by=None):
        """
        Reserve medicine stock when doctor prescribes
        Stock is reserved but NOT deducted yet

        Args:
            prescription_id: The prescription ID
            medicine_id: Medicine to reserve
            quantity: Quantity to reserve
            prescribed_by: Doctor's username

        Returns:
            dict with keys: success, available_before, available_after, error_message
        """
        query = """
            SELECT * FROM reserve_medicine_stock(
                p_prescription_id := %s,
                p_medicine_id := %s,
                p_quantity := %s,
                p_prescribed_by := %s
            )
        """
        try:
            result = execute_query(
                query,
                (prescription_id, medicine_id, quantity, prescribed_by),
                fetch_one=True
            )
            return {
                'success': result['success'],
                'available_before': result['available_before'],
                'available_after': result['available_after'],
                'error_message': result['error_message']
            }
        except Exception as e:
            logger.error(f"Error reserving stock: {e}")
            return {
                'success': False,
                'available_before': 0,
                'available_after': 0,
                'error_message': str(e)
            }

    @staticmethod
    def reserve_multiple_for_prescription(prescription_id, items, prescribed_by=None):
        """
        Reserve multiple medicines for a prescription (atomic operation)
        All-or-nothing: if any reservation fails, all are rolled back

        Args:
            prescription_id: The prescription ID
            items: List of dicts with keys: medicine_id, quantity
            prescribed_by: Doctor's username

        Returns:
            dict with keys: success, results, error_message
        """
        conn = None
        try:
            conn = get_db_connection()
            conn.autocommit = False
            cursor = conn.cursor()

            results = []

            for item in items:
                cursor.execute("""
                    SELECT * FROM reserve_medicine_stock(
                        p_prescription_id := %s,
                        p_medicine_id := %s,
                        p_quantity := %s,
                        p_prescribed_by := %s
                    )
                """, (
                    prescription_id,
                    item['medicine_id'],
                    item['quantity'],
                    prescribed_by
                ))

                result = cursor.fetchone()

                if not result['success']:
                    conn.rollback()
                    cursor.close()
                    close_db_connection(conn)
                    return {
                        'success': False,
                        'results': results,
                        'error_message': f"Failed for medicine {item['medicine_id']}: {result['error_message']}"
                    }

                results.append({
                    'medicine_id': item['medicine_id'],
                    'quantity': item['quantity'],
                    'available_after': result['available_after']
                })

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
            logger.error(f"Error in batch reservation: {e}")
            return {
                'success': False,
                'results': [],
                'error_message': str(e)
            }

    # =========================================================================
    # PHARMACIST INTERFACE - View full stock and dispense
    # =========================================================================

    @staticmethod
    def get_stock_for_pharmacists(search_term=None):
        """
        Get medicine list for pharmacists showing FULL stock details
        (total, reserved, and available)

        Args:
            search_term: Optional search filter

        Returns:
            List of medicines with full stock breakdown
        """
        if search_term:
            query = """
                SELECT * FROM medicine_for_pharmacists
                WHERE medicine_name ILIKE %s
                ORDER BY medicine_name
                LIMIT 50
            """
            return execute_query(query, (f"%{search_term}%",))
        else:
            query = "SELECT * FROM medicine_for_pharmacists ORDER BY medicine_name"
            return execute_query(query)

    @staticmethod
    def get_pending_reservations(prescription_id=None):
        """
        Get pending reservations waiting to be dispensed

        Args:
            prescription_id: Optional filter by prescription

        Returns:
            List of pending reservations with patient and medicine info
        """
        if prescription_id:
            query = """
                SELECT * FROM pending_reservations
                WHERE prescription_id = %s
                ORDER BY reserved_at ASC
            """
            return execute_query(query, (prescription_id,))
        else:
            query = """
                SELECT * FROM pending_reservations
                ORDER BY reserved_at ASC
                LIMIT 100
            """
            return execute_query(query)

    @staticmethod
    def dispense_reserved(item_id, dispensed_by):
        """
        Dispense a reserved medicine (converts reservation to deduction)

        Args:
            item_id: prescription_items.item_id
            dispensed_by: Pharmacist username

        Returns:
            dict with keys: success, new_stock, error_message
        """
        query = """
            SELECT * FROM dispense_reserved_medicine(
                p_item_id := %s,
                p_dispensed_by := %s
            )
        """
        try:
            result = execute_query(query, (item_id, dispensed_by), fetch_one=True)
            return {
                'success': result['success'],
                'new_stock': result['new_stock'],
                'error_message': result['error_message']
            }
        except Exception as e:
            logger.error(f"Error dispensing reserved medicine: {e}")
            return {
                'success': False,
                'new_stock': 0,
                'error_message': str(e)
            }

    @staticmethod
    def dispense_all_for_prescription(prescription_id, dispensed_by):
        """
        Dispense all reserved items for a prescription

        Args:
            prescription_id: The prescription ID
            dispensed_by: Pharmacist username

        Returns:
            dict with keys: success, dispensed_count, failed_items, error_message
        """
        # Get all pending items for this prescription
        items = execute_query("""
            SELECT item_id, medicine_id, quantity
            FROM prescription_items
            WHERE prescription_id = %s AND reservation_status = 'Reserved'
        """, (prescription_id,))

        if not items:
            return {
                'success': False,
                'dispensed_count': 0,
                'failed_items': [],
                'error_message': 'No pending reservations found for this prescription'
            }

        conn = None
        try:
            conn = get_db_connection()
            conn.autocommit = False
            cursor = conn.cursor()

            dispensed_count = 0
            failed_items = []

            for item in items:
                cursor.execute("""
                    SELECT * FROM dispense_reserved_medicine(
                        p_item_id := %s,
                        p_dispensed_by := %s
                    )
                """, (item['item_id'], dispensed_by))

                result = cursor.fetchone()

                if result['success']:
                    dispensed_count += 1
                else:
                    failed_items.append({
                        'item_id': item['item_id'],
                        'medicine_id': item['medicine_id'],
                        'error': result['error_message']
                    })

            if failed_items:
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                return {
                    'success': False,
                    'dispensed_count': 0,
                    'failed_items': failed_items,
                    'error_message': 'Some items failed to dispense'
                }

            conn.commit()
            cursor.close()
            close_db_connection(conn)

            return {
                'success': True,
                'dispensed_count': dispensed_count,
                'failed_items': [],
                'error_message': None
            }

        except Exception as e:
            if conn:
                conn.rollback()
                close_db_connection(conn)
            logger.error(f"Error dispensing prescription: {e}")
            return {
                'success': False,
                'dispensed_count': 0,
                'failed_items': [],
                'error_message': str(e)
            }

    @staticmethod
    def dispense_direct(medicine_id, quantity, prescription_id, dispensed_by, reason=None):
        """
        Direct dispense without prior reservation (pharmacist override)
        Use when:
        - Reservation expired but patient arrived
        - Doctor didn't create proper reservation
        - Partial dispense needed

        Args:
            medicine_id: Medicine to dispense
            quantity: Quantity to dispense
            prescription_id: Related prescription ID
            dispensed_by: Pharmacist username
            reason: Reason for direct dispense

        Returns:
            dict with keys: success, new_stock, new_version, error_message
        """
        query = """
            SELECT * FROM dispense_medicine_direct(
                p_medicine_id := %s,
                p_quantity := %s,
                p_prescription_id := %s,
                p_dispensed_by := %s,
                p_reason := %s
            )
        """
        reason = reason or 'Direct dispense by pharmacist'

        try:
            result = execute_query(
                query,
                (medicine_id, quantity, prescription_id, dispensed_by, reason),
                fetch_one=True
            )
            return {
                'success': result['success'],
                'new_stock': result['new_stock'],
                'new_version': result['new_version'],
                'error_message': result['error_message']
            }
        except Exception as e:
            logger.error(f"Error in direct dispense: {e}")
            return {
                'success': False,
                'new_stock': 0,
                'new_version': 0,
                'error_message': str(e)
            }

    @staticmethod
    def cancel_reservation(item_id, cancelled_by, reason=None):
        """
        Cancel a reservation and release stock

        Args:
            item_id: prescription_items.item_id
            cancelled_by: Username of person cancelling
            reason: Reason for cancellation

        Returns:
            dict with keys: success, released_quantity, error_message
        """
        query = """
            SELECT * FROM cancel_medicine_reservation(
                p_item_id := %s,
                p_cancelled_by := %s,
                p_reason := %s
            )
        """
        reason = reason or 'Cancelled by pharmacist'

        try:
            result = execute_query(query, (item_id, cancelled_by, reason), fetch_one=True)
            return {
                'success': result['success'],
                'released_quantity': result['released_quantity'],
                'error_message': result['error_message']
            }
        except Exception as e:
            logger.error(f"Error cancelling reservation: {e}")
            return {
                'success': False,
                'released_quantity': 0,
                'error_message': str(e)
            }

    @staticmethod
    def cancel_all_for_prescription(prescription_id, cancelled_by, reason=None):
        """
        Cancel all reservations for a prescription

        Args:
            prescription_id: The prescription ID
            cancelled_by: Username of person cancelling
            reason: Reason for cancellation

        Returns:
            dict with keys: success, cancelled_count, error_message
        """
        items = execute_query("""
            SELECT item_id FROM prescription_items
            WHERE prescription_id = %s AND reservation_status = 'Reserved'
        """, (prescription_id,))

        if not items:
            return {
                'success': True,
                'cancelled_count': 0,
                'error_message': 'No pending reservations to cancel'
            }

        cancelled_count = 0
        for item in items:
            result = MedicineReservation.cancel_reservation(
                item['item_id'],
                cancelled_by,
                reason
            )
            if result['success']:
                cancelled_count += 1

        return {
            'success': True,
            'cancelled_count': cancelled_count,
            'error_message': None
        }

    # =========================================================================
    # ADMIN INTERFACE - Expire old reservations
    # =========================================================================

    @staticmethod
    def expire_old_reservations(hours_old=24):
        """
        Expire reservations older than specified hours
        Should be called periodically (e.g., hourly cron job)

        Args:
            hours_old: Hours after which reservations expire (default 24)

        Returns:
            dict with keys: expired_count, released_quantity
        """
        query = "SELECT * FROM expire_old_reservations(%s)"
        try:
            result = execute_query(query, (hours_old,), fetch_one=True)
            return {
                'expired_count': result['expired_count'],
                'released_quantity': result['released_quantity']
            }
        except Exception as e:
            logger.error(f"Error expiring reservations: {e}")
            return {
                'expired_count': 0,
                'released_quantity': 0
            }

    # =========================================================================
    # REPORTING
    # =========================================================================

    @staticmethod
    def get_reservation_summary():
        """
        Get summary of all current reservations

        Returns:
            dict with reservation statistics
        """
        query = """
            SELECT
                COUNT(*) as total_reservations,
                SUM(quantity) as total_quantity_reserved,
                COUNT(DISTINCT medicine_id) as unique_medicines,
                COUNT(DISTINCT prescription_id) as unique_prescriptions,
                MIN(reserved_at) as oldest_reservation,
                AVG(EXTRACT(EPOCH FROM (NOW() - reserved_at))/3600)::numeric(10,2) as avg_hours_pending
            FROM prescription_items
            WHERE reservation_status = 'Reserved'
        """
        return execute_query(query, fetch_one=True)

    @staticmethod
    def get_medicines_with_reservations():
        """
        Get list of medicines that have pending reservations

        Returns:
            List of medicines with reservation details
        """
        query = """
            SELECT
                m.medicine_id,
                m.medicine_name,
                m.stock_quantity as total_stock,
                m.reserved_quantity as total_reserved,
                (m.stock_quantity - m.reserved_quantity) as available,
                COUNT(pi.item_id) as pending_prescriptions,
                SUM(pi.quantity) as total_quantity_pending
            FROM medicines m
            JOIN prescription_items pi ON m.medicine_id = pi.medicine_id
            WHERE pi.reservation_status = 'Reserved'
            GROUP BY m.medicine_id, m.medicine_name, m.stock_quantity, m.reserved_quantity
            ORDER BY m.reserved_quantity DESC
        """
        return execute_query(query)
