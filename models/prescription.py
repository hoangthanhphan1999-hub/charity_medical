"""
Prescription model and database operations

Updated to use SOFT RESERVATION system:
- When doctor prescribes: Stock is RESERVED (not deducted)
- When pharmacist dispenses: Reservation is converted to actual deduction
- If prescription cancelled/expired: Reservation is released

This prevents race conditions between doctors viewing stock and pharmacists dispensing.
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Prescription:
    """Prescription model class"""

    @staticmethod
    def create(patient_id, doctor_id, chief_complaint, diagnosis, notes, prescription_items,
               prescribed_by=None, event_id=None):
        """
        Create a new prescription with items and RESERVE stock (not deduct)

        Args:
            patient_id: Patient ID
            doctor_id: Doctor ID
            chief_complaint: Patient's chief complaint
            diagnosis: Doctor's diagnosis
            notes: Additional notes
            prescription_items: List of dicts with medicine_id, quantity, dosage, frequency, duration
            prescribed_by: Username of doctor (for audit trail)
            event_id: Event ID for multi-event support

        Returns:
            Prescription ID if successful

        Note:
            This creates RESERVATIONS for the medicines, not actual deductions.
            Stock is only deducted when pharmacist dispenses.
        """
        conn = None
        try:
            from models.database import get_db_connection, close_db_connection

            conn = get_db_connection()
            cursor = conn.cursor()

            # Create prescription
            query = """
                INSERT INTO prescriptions (patient_id, doctor_id, chief_complaint, diagnosis, notes, event_id)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING prescription_id
            """
            cursor.execute(query, (patient_id, doctor_id, chief_complaint, diagnosis, notes, event_id))
            result = cursor.fetchone()
            prescription_id = result['prescription_id']

            # Check if reservation system is available (new tables exist)
            use_reservation_system = Prescription._check_reservation_system_available(cursor)

            # Check if this event's org has a cabinet (use org_medicines instead)
            org_id = None
            if event_id:
                from utils.event import get_event_org_id
                org_id = get_event_org_id(event_id)

            # Add prescription items and reserve stock
            for item in prescription_items:
                if use_reservation_system:
                    # NEW SYSTEM: Reserve stock (soft reservation)
                    # Priority: org_medicines > event_medicines > global medicines
                    if org_id:
                        cursor.execute("""
                            SELECT stock_quantity, reserved_quantity,
                                   (stock_quantity - reserved_quantity) as available
                            FROM org_medicines
                            WHERE medicine_id = %s AND org_id = %s
                            FOR UPDATE
                        """, (item['medicine_id'], org_id))
                    elif event_id:
                        cursor.execute("""
                            SELECT stock_quantity, reserved_quantity,
                                   (stock_quantity - reserved_quantity) as available
                            FROM event_medicines
                            WHERE medicine_id = %s AND event_id = %s
                            FOR UPDATE
                        """, (item['medicine_id'], event_id))
                    else:
                        cursor.execute("""
                            SELECT stock_quantity, reserved_quantity,
                                   (stock_quantity - reserved_quantity) as available
                            FROM medicines
                            WHERE medicine_id = %s
                            FOR UPDATE
                        """, (item['medicine_id'],))

                    stock_info = cursor.fetchone()
                    if not stock_info:
                        raise ValueError(f"Medicine ID {item['medicine_id']} not found")

                    if stock_info['available'] < item['quantity']:
                        # Get medicine name for better error message
                        cursor.execute("SELECT medicine_name FROM medicines WHERE medicine_id = %s",
                                     (item['medicine_id'],))
                        med_name = cursor.fetchone()
                        med_name = med_name['medicine_name'] if med_name else f"ID {item['medicine_id']}"
                        raise ValueError(
                            f"Insufficient stock for {med_name}. "
                            f"Available: {stock_info['available']}, Requested: {item['quantity']}"
                        )

                    # Create prescription_items entry with reservation info
                    item_query = """
                        INSERT INTO prescription_items
                        (prescription_id, medicine_id, quantity, dosage, frequency, duration,
                         reserved_at, reservation_status)
                        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, 'Reserved')
                        RETURNING item_id
                    """
                    cursor.execute(item_query, (
                        prescription_id,
                        item['medicine_id'],
                        item['quantity'],
                        item.get('dosage', ''),
                        item.get('frequency', ''),
                        item.get('duration', '')
                    ))

                    # Update reserved_quantity in appropriate table
                    if org_id:
                        cursor.execute("""
                            UPDATE org_medicines
                            SET reserved_quantity = reserved_quantity + %s,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE medicine_id = %s AND org_id = %s
                        """, (item['quantity'], item['medicine_id'], org_id))
                    elif event_id:
                        cursor.execute("""
                            UPDATE event_medicines
                            SET reserved_quantity = reserved_quantity + %s,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE medicine_id = %s AND event_id = %s
                        """, (item['quantity'], item['medicine_id'], event_id))
                    else:
                        cursor.execute("""
                            UPDATE medicines
                            SET reserved_quantity = reserved_quantity + %s,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE medicine_id = %s
                        """, (item['quantity'], item['medicine_id']))

                    # Log the reservation
                    cursor.execute("""
                        INSERT INTO medicine_stock_log
                        (medicine_id, change_amount, reason, prescription_id, performed_by,
                         previous_quantity, new_quantity, event_id)
                        VALUES (%s, 0, %s, %s, %s, %s, %s, %s)
                    """, (
                        item['medicine_id'],
                        f"Reserved for prescription #{prescription_id}",
                        prescription_id,
                        prescribed_by or f"Doctor ID: {doctor_id}",
                        stock_info['stock_quantity'],
                        stock_info['stock_quantity'],  # Stock unchanged, only reserved
                        event_id
                    ))

                else:
                    # OLD SYSTEM: Direct deduction (fallback for backward compatibility)
                    item_query = """
                        INSERT INTO prescription_items
                        (prescription_id, medicine_id, quantity, dosage, frequency, duration)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """
                    cursor.execute(item_query, (
                        prescription_id,
                        item['medicine_id'],
                        item['quantity'],
                        item.get('dosage', ''),
                        item.get('frequency', ''),
                        item.get('duration', '')
                    ))

                    # Deduct medicine stock directly (old behavior)
                    from models.medicine import Medicine
                    Medicine.deduct_stock(
                        item['medicine_id'],
                        item['quantity'],
                        prescription_id=prescription_id,
                        performed_by=prescribed_by or f"Doctor ID: {doctor_id}",
                        cursor=cursor
                    )

            # Add to pharmacy print queue
            queue_query = """
                INSERT INTO pharmacy_print_queue (prescription_id, status, event_id)
                VALUES (%s, 'Pending', %s)
            """
            cursor.execute(queue_query, (prescription_id, event_id))

            # Update patient status
            from models.patient import Patient
            Patient.update_status(patient_id, 'In Pharmacy Queue')

            conn.commit()
            cursor.close()

            logger.info(f"Created prescription {prescription_id} with "
                       f"{'reservations' if use_reservation_system else 'direct deductions'}")

            return prescription_id

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error creating prescription: {e}")
            raise

        finally:
            if conn:
                close_db_connection(conn)

    @staticmethod
    def _check_reservation_system_available(cursor):
        """Check if the reservation system tables/columns exist"""
        try:
            cursor.execute("""
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'medicines' AND column_name = 'reserved_quantity'
            """)
            has_reserved_column = cursor.fetchone() is not None

            cursor.execute("""
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
            """)
            has_status_column = cursor.fetchone() is not None

            return has_reserved_column and has_status_column
        except:
            return False

    @staticmethod
    def get_by_id(prescription_id):
        """Get prescription with all details including items"""
        query = """
            SELECT p.*, d.doctor_name, d.specialty,
                   pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id,
                   COALESCE(
                       json_agg(
                           json_build_object(
                               'item_id', pi.item_id,
                               'medicine_id', m.medicine_id,
                               'medicine_name', m.medicine_name,
                               'quantity', pi.quantity,
                               'dosage', pi.dosage,
                               'frequency', pi.frequency,
                               'duration', pi.duration,
                               'unit', m.unit
                           ) ORDER BY pi.item_id
                       ) FILTER (WHERE pi.item_id IS NOT NULL),
                       '[]'
                   ) as items
            FROM prescriptions p
            JOIN doctors d ON p.doctor_id = d.doctor_id
            JOIN patients pat ON p.patient_id = pat.patient_id
            LEFT JOIN prescription_items pi ON p.prescription_id = pi.prescription_id
            LEFT JOIN medicines m ON pi.medicine_id = m.medicine_id
            WHERE p.prescription_id = %s
            GROUP BY p.prescription_id, d.doctor_name, d.specialty,
                     pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id
        """
        return execute_query(query, (prescription_id,), fetch_one=True)

    @staticmethod
    def get_count_today(event_id=None):
        """Get count of prescriptions created today or for an event"""
        if event_id:
            query = """
                SELECT COUNT(*) as count
                FROM prescriptions
                WHERE event_id = %s
            """
            result = execute_query(query, (event_id,), fetch_one=True)
        else:
            query = """
                SELECT COUNT(*) as count
                FROM prescriptions
                WHERE DATE(created_at) = CURRENT_DATE
            """
            result = execute_query(query, fetch_one=True)
        return result['count'] if result else 0


class PharmacyQueue:
    """Pharmacy print queue model"""

    @staticmethod
    def get_queue(status=None, event_id=None):
        """
        Get pharmacy print queue

        Args:
            status: Optional filter by status ('Pending' or 'Printed')
            event_id: Optional event filter

        Returns:
            List of prescriptions in pharmacy queue
        """
        if event_id:
            event_filter = "AND pq.event_id = %s"
        else:
            event_filter = "AND DATE(pq.created_at) = CURRENT_DATE"

        if status:
            query = f"""
                SELECT pq.*, p.prescription_id, p.created_at as prescription_created,
                       pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id,
                       d.doctor_name,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as item_count
                FROM pharmacy_print_queue pq
                JOIN prescriptions p ON pq.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE pq.status = %s
                {event_filter}
                ORDER BY pq.created_at ASC
            """
            if event_id:
                return execute_query(query, (status, event_id))
            return execute_query(query, (status,))
        else:
            query = f"""
                SELECT pq.*, p.prescription_id, p.created_at as prescription_created,
                       pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id,
                       d.doctor_name,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as item_count
                FROM pharmacy_print_queue pq
                JOIN prescriptions p ON pq.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE 1=1
                {event_filter}
                ORDER BY pq.status ASC, pq.created_at ASC
            """
            if event_id:
                return execute_query(query, (event_id,))
            return execute_query(query)

    @staticmethod
    def mark_as_printed(queue_id, printed_by, notes=None):
        """Mark prescription as printed/dispensed"""
        query = """
            UPDATE pharmacy_print_queue
            SET status = 'Printed', printed_by = %s, printed_at = CURRENT_TIMESTAMP, notes = %s
            WHERE queue_id = %s
            RETURNING prescription_id
        """
        result = execute_query(query, (printed_by, notes, queue_id), fetch_one=True)

        if result:
            # Get patient_id from prescription and update status
            patient_query = "SELECT patient_id FROM prescriptions WHERE prescription_id = %s"
            patient_result = execute_query(patient_query, (result['prescription_id'],), fetch_one=True)

            if patient_result:
                from models.patient import Patient
                Patient.update_status(patient_result['patient_id'], 'Completed')

        return result

    @staticmethod
    def get_count_today(status=None, event_id=None):
        """Get count of pharmacy queue items today or for an event"""
        if event_id:
            if status:
                query = """
                    SELECT COUNT(*) as count
                    FROM pharmacy_print_queue
                    WHERE status = %s AND event_id = %s
                """
                result = execute_query(query, (status, event_id), fetch_one=True)
            else:
                query = """
                    SELECT COUNT(*) as count
                    FROM pharmacy_print_queue
                    WHERE event_id = %s
                """
                result = execute_query(query, (event_id,), fetch_one=True)
        else:
            if status:
                query = """
                    SELECT COUNT(*) as count
                    FROM pharmacy_print_queue
                    WHERE status = %s
                    AND DATE(created_at) = CURRENT_DATE
                """
                result = execute_query(query, (status,), fetch_one=True)
            else:
                query = """
                    SELECT COUNT(*) as count
                    FROM pharmacy_print_queue
                    WHERE DATE(created_at) = CURRENT_DATE
                """
                result = execute_query(query, fetch_one=True)

        return result['count'] if result else 0
