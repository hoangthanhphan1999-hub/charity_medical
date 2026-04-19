"""
Prescription model and database operations
"""
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class Prescription:
    """Prescription model class"""

    @staticmethod
    def create(patient_id, doctor_id, chief_complaint, diagnosis, notes, prescription_items):
        """
        Create a new prescription with items

        Args:
            patient_id: Patient ID
            doctor_id: Doctor ID
            chief_complaint: Patient's chief complaint
            diagnosis: Doctor's diagnosis
            notes: Additional notes
            prescription_items: List of dicts with medicine_id, quantity, dosage, frequency, duration

        Returns:
            Prescription ID if successful
        """
        conn = None
        try:
            from models.database import get_db_connection, close_db_connection

            conn = get_db_connection()
            cursor = conn.cursor()

            # Create prescription
            query = """
                INSERT INTO prescriptions (patient_id, doctor_id, chief_complaint, diagnosis, notes)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING prescription_id
            """
            cursor.execute(query, (patient_id, doctor_id, chief_complaint, diagnosis, notes))
            result = cursor.fetchone()
            prescription_id = result['prescription_id']

            # Add prescription items
            for item in prescription_items:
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

                # Deduct medicine stock
                from models.medicine import Medicine
                Medicine.deduct_stock(
                    item['medicine_id'],
                    item['quantity'],
                    prescription_id=prescription_id,
                    performed_by=f"Doctor ID: {doctor_id}",
                    cursor=cursor
                )

            # Add to pharmacy print queue
            queue_query = """
                INSERT INTO pharmacy_print_queue (prescription_id, status)
                VALUES (%s, 'Pending')
            """
            cursor.execute(queue_query, (prescription_id,))

            # Update patient status
            from models.patient import Patient
            Patient.update_status(patient_id, 'In Pharmacy Queue')

            conn.commit()
            cursor.close()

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
    def get_count_today():
        """Get count of prescriptions created today"""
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
    def get_queue(status=None):
        """
        Get pharmacy print queue

        Args:
            status: Optional filter by status ('Pending' or 'Printed')

        Returns:
            List of prescriptions in pharmacy queue
        """
        if status:
            query = """
                SELECT pq.*, p.prescription_id, p.created_at as prescription_created,
                       pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id,
                       d.doctor_name,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as item_count
                FROM pharmacy_print_queue pq
                JOIN prescriptions p ON pq.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE pq.status = %s
                AND DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.created_at ASC
            """
            return execute_query(query, (status,))
        else:
            query = """
                SELECT pq.*, p.prescription_id, p.created_at as prescription_created,
                       pat.first_name, pat.last_name, pat.age, pat.gender, pat.national_id,
                       d.doctor_name,
                       (SELECT COUNT(*) FROM prescription_items WHERE prescription_id = p.prescription_id) as item_count
                FROM pharmacy_print_queue pq
                JOIN prescriptions p ON pq.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE DATE(pq.created_at) = CURRENT_DATE
                ORDER BY pq.status ASC, pq.created_at ASC
            """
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
    def get_count_today(status=None):
        """Get count of pharmacy queue items today"""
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
