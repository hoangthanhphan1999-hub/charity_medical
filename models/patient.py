"""
Patient model and database operations
Updated for master_patients + event-scoped patients pattern:
  - master_patients: global registry, unique by national_id
  - patients: per-event records, linked to master_patients via master_patient_id
"""
from models.database import execute_query
import qrcode
import io
import base64
from datetime import datetime, date
import logging

logger = logging.getLogger(__name__)


class Patient:
    """Patient model class"""

    @staticmethod
    def calculate_age(date_of_birth):
        """Calculate age from date of birth"""
        today = date.today()
        if isinstance(date_of_birth, str):
            dob = datetime.strptime(date_of_birth, '%Y-%m-%d').date()
        else:
            dob = date_of_birth

        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return age

    @staticmethod
    def generate_qr_code(national_id):
        """Generate QR code data from national ID"""
        return f"QR-{national_id}"

    @staticmethod
    def get_or_create_master(national_id, first_name, last_name, date_of_birth,
                             gender, phone_number=None):
        """
        Get or create a master patient record.
        If the national_id already exists, updates demographics and returns existing.
        If not, creates a new master record.

        Returns:
            (master_patient_id, is_new) tuple
        """
        age = Patient.calculate_age(date_of_birth)

        # Check if master record exists
        existing = execute_query(
            "SELECT master_patient_id FROM master_patients WHERE national_id = %s",
            (national_id,), fetch_one=True
        )

        if existing:
            # Update demographics in case they changed
            execute_query(
                """UPDATE master_patients
                   SET first_name = %s, last_name = %s, date_of_birth = %s,
                       age = %s, gender = %s, phone_number = COALESCE(%s, phone_number)
                   WHERE master_patient_id = %s""",
                (first_name, last_name, date_of_birth, age, gender,
                 phone_number, existing['master_patient_id']),
                fetch=False
            )
            return existing['master_patient_id'], False

        # Create new master record
        result = execute_query(
            """INSERT INTO master_patients (national_id, first_name, last_name,
                                           date_of_birth, age, gender, phone_number)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               RETURNING master_patient_id""",
            (national_id, first_name, last_name, date_of_birth, age, gender, phone_number),
            fetch_one=True
        )
        return result['master_patient_id'], True

    @staticmethod
    def create(national_id, first_name, last_name, date_of_birth, gender,
               phone_number=None, event_id=None):
        """
        Register a patient for an event.
        1. Creates/updates master_patients record
        2. Creates event-scoped patients record (if not already registered at this event)
        3. Returns patient_id (event-scoped)
        """
        try:
            # Step 1: Get or create master record
            master_id, is_new_master = Patient.get_or_create_master(
                national_id, first_name, last_name, date_of_birth, gender, phone_number
            )

            # Calculate age
            age = Patient.calculate_age(date_of_birth)

            # Generate QR code data
            qr_code_data = Patient.generate_qr_code(national_id)

            # Step 2: Check if already registered at this event
            if event_id:
                existing_event_patient = execute_query(
                    """SELECT patient_id FROM patients
                       WHERE national_id = %s AND event_id = %s""",
                    (national_id, event_id), fetch_one=True
                )
                if existing_event_patient:
                    return existing_event_patient['patient_id']

            # Step 3: Create event-scoped patient record
            query = """
                INSERT INTO patients (national_id, first_name, last_name, date_of_birth,
                                    age, gender, phone_number, qr_code_data,
                                    current_status, event_id, master_patient_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Registered', %s, %s)
                RETURNING patient_id
            """
            params = (national_id, first_name, last_name, date_of_birth,
                     age, gender, phone_number, qr_code_data, event_id, master_id)

            result = execute_query(query, params, fetch_one=True)
            if result:
                return result['patient_id']
            return None

        except Exception as e:
            logger.error(f"Error creating patient: {e}")
            raise

    @staticmethod
    def get_by_id(patient_id):
        """Get patient by ID (event-scoped)"""
        query = "SELECT * FROM patients WHERE patient_id = %s"
        return execute_query(query, (patient_id,), fetch_one=True)

    @staticmethod
    def get_by_national_id(national_id, event_id=None):
        """Get patient by national ID, optionally scoped to an event"""
        if event_id:
            query = "SELECT * FROM patients WHERE national_id = %s AND event_id = %s"
            return execute_query(query, (national_id, event_id), fetch_one=True)
        else:
            query = "SELECT * FROM patients WHERE national_id = %s ORDER BY created_at DESC LIMIT 1"
            return execute_query(query, (national_id,), fetch_one=True)

    @staticmethod
    def get_master_by_national_id(national_id):
        """Get master patient record by national ID"""
        query = "SELECT * FROM master_patients WHERE national_id = %s"
        return execute_query(query, (national_id,), fetch_one=True)

    @staticmethod
    def get_master_history(national_id):
        """Get a patient's history across ALL events"""
        query = """
            SELECT p.*, ec.event_name, ec.event_date, ec.location as event_location
            FROM patients p
            LEFT JOIN event_configuration ec ON p.event_id = ec.config_id
            WHERE p.national_id = %s
            ORDER BY p.created_at DESC
        """
        return execute_query(query, (national_id,))

    @staticmethod
    def get_by_qr_code(qr_code_data, event_id=None):
        """Get patient by QR code"""
        if event_id:
            query = "SELECT * FROM patients WHERE qr_code_data = %s AND event_id = %s"
            return execute_query(query, (qr_code_data, event_id), fetch_one=True)
        else:
            query = "SELECT * FROM patients WHERE qr_code_data = %s ORDER BY created_at DESC LIMIT 1"
            return execute_query(query, (qr_code_data,), fetch_one=True)

    @staticmethod
    def search(search_term, event_id=None):
        """Search patients by name, national ID, or QR code"""
        if event_id:
            query = """
                SELECT * FROM patients
                WHERE event_id = %s
                AND (first_name ILIKE %s
                   OR last_name ILIKE %s
                   OR national_id ILIKE %s
                   OR qr_code_data ILIKE %s)
                ORDER BY created_at DESC
                LIMIT 20
            """
            search_pattern = f"%{search_term}%"
            return execute_query(query, (event_id, search_pattern, search_pattern,
                                        search_pattern, search_pattern))
        else:
            query = """
                SELECT * FROM patients
                WHERE first_name ILIKE %s
                   OR last_name ILIKE %s
                   OR national_id ILIKE %s
                   OR qr_code_data ILIKE %s
                ORDER BY created_at DESC
                LIMIT 20
            """
            search_pattern = f"%{search_term}%"
            return execute_query(query, (search_pattern, search_pattern,
                                        search_pattern, search_pattern))

    @staticmethod
    def update_status(patient_id, new_status):
        """Update patient's current status"""
        query = "UPDATE patients SET current_status = %s WHERE patient_id = %s"
        execute_query(query, (new_status, patient_id), fetch=False)

    @staticmethod
    def get_history(patient_id):
        """
        Get patient's complete medical history including prescriptions and
        ultrasound results.

        Uses a single query with JSON aggregation to fetch the patient record,
        all prescriptions (with their items), and ultrasound results — avoiding
        the previous N+1 round-trip pattern.

        Cross-event history still requires a separate query because it uses
        national_id which belongs to master_patients.
        """
        # Single query: patient + prescriptions (with items) + ultrasound results
        combined_query = """
            WITH patient_data AS (
                SELECT p.*,
                       ec.event_name, ec.event_date, ec.location AS event_location
                FROM patients p
                LEFT JOIN event_configuration ec ON p.event_id = ec.config_id
                WHERE p.patient_id = %(patient_id)s
            ),
            prescription_data AS (
                SELECT
                    pr.prescription_id,
                    pr.patient_id,
                    pr.chief_complaint,
                    pr.diagnosis,
                    pr.notes,
                    pr.created_at,
                    d.doctor_name,
                    d.specialty,
                    COALESCE(
                        json_agg(
                            json_build_object(
                                'medicine_name', m.medicine_name,
                                'quantity',      pi.quantity,
                                'dosage',        pi.dosage,
                                'frequency',     pi.frequency,
                                'duration',      pi.duration
                            ) ORDER BY pi.item_id
                        ) FILTER (WHERE pi.item_id IS NOT NULL),
                        '[]'::json
                    ) AS items
                FROM prescriptions pr
                JOIN doctors d ON pr.doctor_id = d.doctor_id
                LEFT JOIN prescription_items pi ON pr.prescription_id = pi.prescription_id
                LEFT JOIN medicines m ON pi.medicine_id = m.medicine_id
                WHERE pr.patient_id = %(patient_id)s
                GROUP BY
                    pr.prescription_id, pr.chief_complaint, pr.diagnosis,
                    pr.notes, pr.created_at,
                    d.doctor_id, d.doctor_name, d.specialty
                ORDER BY pr.created_at DESC
            ),
            ultrasound_data AS (
                SELECT
                    ur.*,
                    r.room_number
                FROM ultrasound_results ur
                LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
                WHERE ur.patient_id = %(patient_id)s
                ORDER BY ur.performed_at DESC
            )
            SELECT
                row_to_json(pd.*)                        AS patient,
                COALESCE(
                    (SELECT json_agg(row_to_json(prd.*)) FROM prescription_data prd),
                    '[]'::json
                )                                        AS prescriptions,
                COALESCE(
                    (SELECT json_agg(row_to_json(ud.*))  FROM ultrasound_data ud),
                    '[]'::json
                )                                        AS ultrasound_results
            FROM patient_data pd
        """
        row = execute_query(combined_query, {'patient_id': patient_id}, fetch_one=True)

        if not row:
            return None

        patient_json = row['patient']
        if patient_json is None:
            return None

        # Cross-event history: separate query using national_id
        national_id = patient_json.get('national_id') if isinstance(patient_json, dict) else None
        cross_event_history = []
        if national_id:
            history_rows = Patient.get_master_history(national_id)
            if history_rows:
                cross_event_history = [dict(r) for r in history_rows]

        return {
            'patient':            patient_json,
            'prescriptions':      row['prescriptions'] or [],
            'ultrasound_results': row['ultrasound_results'] or [],
            'cross_event_history': cross_event_history,
        }

    @staticmethod
    def get_count_today(event_id=None):
        """Get count of patients registered today or for a specific event"""
        if event_id:
            query = """
                SELECT COUNT(*) as count
                FROM patients
                WHERE event_id = %s
            """
            result = execute_query(query, (event_id,), fetch_one=True)
        else:
            query = """
                SELECT COUNT(*) as count
                FROM patients
                WHERE DATE(created_at) = CURRENT_DATE
            """
            result = execute_query(query, fetch_one=True)
        return result['count'] if result else 0

    @staticmethod
    def get_all_today(event_id=None):
        """Get all patients registered today or for current event"""
        if event_id:
            query = """
                SELECT * FROM patients
                WHERE event_id = %s
                ORDER BY created_at DESC
            """
            return execute_query(query, (event_id,))
        else:
            query = """
                SELECT * FROM patients
                WHERE DATE(created_at) = CURRENT_DATE
                ORDER BY created_at DESC
            """
            return execute_query(query)
