"""
Blood Test Model
Handles blood test orders and results
"""

from models.database import execute_query
import logging
import json

logger = logging.getLogger(__name__)


class BloodTestOrder:
    """Blood test order management"""

    @staticmethod
    def create(patient_id, ordered_by_doctor_id, test_types, priority='Normal', notes='', ordered_by_user_id=None, event_id=None):
        """
        Create a new blood test order

        Args:
            patient_id: Patient ID
            ordered_by_doctor_id: Doctor who ordered the test
            test_types: List of test types (e.g., ['CBC', 'Metabolic Panel'])
            priority: Normal, Urgent, or STAT
            notes: Additional notes
            ordered_by_user_id: User ID who created the order
            event_id: Event ID for multi-event support

        Returns:
            order_id
        """
        # Convert test_types list to JSON string
        test_types_json = json.dumps(test_types) if isinstance(test_types, list) else test_types

        query = """
            INSERT INTO blood_test_orders
            (patient_id, ordered_by_doctor_id, test_types, priority, notes, ordered_by_user_id, status, event_id)
            VALUES (%s, %s, %s, %s, %s, %s, 'Pending', %s)
            RETURNING order_id
        """
        result = execute_query(
            query,
            (patient_id, ordered_by_doctor_id, test_types_json, priority, notes, ordered_by_user_id, event_id),
            fetch_one=True
        )

        if result:
            logger.info(f"Created blood test order {result['order_id']} for patient {patient_id}")
            return result['order_id']
        return None

    @staticmethod
    def get_by_id(order_id):
        """Get blood test order by ID"""
        query = """
            SELECT bto.*,
                   p.first_name || ' ' || p.last_name as patient_name,
                   p.age, p.gender, p.national_id,
                   d.doctor_name,
                   u.full_name as ordered_by_name
            FROM blood_test_orders bto
            JOIN patients p ON bto.patient_id = p.patient_id
            JOIN doctors d ON bto.ordered_by_doctor_id = d.doctor_id
            LEFT JOIN users u ON bto.ordered_by_user_id = u.user_id
            WHERE bto.order_id = %s
        """
        return execute_query(query, (order_id,), fetch_one=True)

    @staticmethod
    def get_by_patient(patient_id):
        """Get all blood test orders for a patient"""
        query = """
            SELECT bto.*,
                   d.doctor_name,
                   u.full_name as ordered_by_name
            FROM blood_test_orders bto
            JOIN doctors d ON bto.ordered_by_doctor_id = d.doctor_id
            LEFT JOIN users u ON bto.ordered_by_user_id = u.user_id
            WHERE bto.patient_id = %s
            ORDER BY bto.created_at DESC
        """
        return execute_query(query, (patient_id,))

    @staticmethod
    def get_pending(event_id=None):
        """Get all pending blood test orders (for blood test queue)"""
        if event_id:
            query = """
                SELECT bto.*,
                       p.first_name || ' ' || p.last_name as patient_name,
                       p.age, p.gender, p.national_id,
                       d.doctor_name,
                       u.full_name as ordered_by_name
                FROM blood_test_orders bto
                JOIN patients p ON bto.patient_id = p.patient_id
                JOIN doctors d ON bto.ordered_by_doctor_id = d.doctor_id
                LEFT JOIN users u ON bto.ordered_by_user_id = u.user_id
                WHERE bto.status IN ('Pending', 'In Progress')
                AND bto.event_id = %s
                ORDER BY
                    CASE bto.priority
                        WHEN 'STAT' THEN 1
                        WHEN 'Urgent' THEN 2
                        ELSE 3
                    END,
                    bto.created_at
            """
            return execute_query(query, (event_id,))
        else:
            query = """
                SELECT bto.*,
                       p.first_name || ' ' || p.last_name as patient_name,
                       p.age, p.gender, p.national_id,
                       d.doctor_name,
                       u.full_name as ordered_by_name
                FROM blood_test_orders bto
                JOIN patients p ON bto.patient_id = p.patient_id
                JOIN doctors d ON bto.ordered_by_doctor_id = d.doctor_id
                LEFT JOIN users u ON bto.ordered_by_user_id = u.user_id
                WHERE bto.status IN ('Pending', 'In Progress')
                AND DATE(bto.created_at) = CURRENT_DATE
                ORDER BY
                    CASE bto.priority
                        WHEN 'STAT' THEN 1
                        WHEN 'Urgent' THEN 2
                        ELSE 3
                    END,
                    bto.created_at
            """
            return execute_query(query)

    @staticmethod
    def update_status(order_id, status):
        """Update blood test order status"""
        query = """
            UPDATE blood_test_orders
            SET status = %s, updated_at = CURRENT_TIMESTAMP
            WHERE order_id = %s
        """
        execute_query(query, (status, order_id), fetch=False)
        logger.info(f"Updated blood test order {order_id} status to {status}")


class BloodTestResult:
    """Blood test result management"""

    @staticmethod
    def create(order_id, patient_id, test_type, test_name, result_value, unit, reference_range,
               is_abnormal=False, performed_by_user_id=None, notes='', event_id=None):
        """
        Create a blood test result

        Args:
            order_id: Blood test order ID
            patient_id: Patient ID
            test_type: Category (CBC, Metabolic Panel, etc.)
            test_name: Specific test name
            result_value: Test result
            unit: Unit of measurement
            reference_range: Normal range
            is_abnormal: Whether result is outside normal range
            performed_by_user_id: User who performed/entered the test
            notes: Additional notes
            event_id: Event ID for multi-event support

        Returns:
            result_id
        """
        query = """
            INSERT INTO blood_test_results
            (order_id, patient_id, test_type, test_name, result_value, unit, reference_range,
             is_abnormal, performed_by_user_id, notes, event_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING result_id
        """
        result = execute_query(
            query,
            (order_id, patient_id, test_type, test_name, result_value, unit, reference_range,
             is_abnormal, performed_by_user_id, notes, event_id),
            fetch_one=True
        )

        if result:
            logger.info(f"Created blood test result {result['result_id']} for order {order_id}")
            return result['result_id']
        return None

    @staticmethod
    def get_by_order(order_id):
        """Get all results for a blood test order"""
        query = """
            SELECT btr.*,
                   u.full_name as performed_by_name
            FROM blood_test_results btr
            LEFT JOIN users u ON btr.performed_by_user_id = u.user_id
            WHERE btr.order_id = %s
            ORDER BY btr.test_type, btr.test_name
        """
        return execute_query(query, (order_id,))

    @staticmethod
    def get_by_patient(patient_id):
        """Get all blood test results for a patient"""
        query = """
            SELECT btr.*,
                   bto.created_at as order_date,
                   d.doctor_name as ordered_by_doctor,
                   u.full_name as performed_by_name
            FROM blood_test_results btr
            JOIN blood_test_orders bto ON btr.order_id = bto.order_id
            JOIN doctors d ON bto.ordered_by_doctor_id = d.doctor_id
            LEFT JOIN users u ON btr.performed_by_user_id = u.user_id
            WHERE btr.patient_id = %s
            ORDER BY btr.performed_at DESC
        """
        return execute_query(query, (patient_id,))


class BloodTestType:
    """Blood test type reference data"""

    @staticmethod
    def get_all():
        """Get all available blood test types"""
        query = """
            SELECT * FROM blood_test_types
            WHERE is_active = TRUE
            ORDER BY category, test_name
        """
        return execute_query(query)

    @staticmethod
    def get_by_category(category):
        """Get blood tests by category"""
        query = """
            SELECT * FROM blood_test_types
            WHERE category = %s AND is_active = TRUE
            ORDER BY test_name
        """
        return execute_query(query, (category,))

    @staticmethod
    def get_categories():
        """Get list of test categories"""
        query = """
            SELECT DISTINCT category
            FROM blood_test_types
            WHERE is_active = TRUE
            ORDER BY category
        """
        results = execute_query(query)
        return [r['category'] for r in results] if results else []
