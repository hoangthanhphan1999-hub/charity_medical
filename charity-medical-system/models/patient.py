"""
Patient model and database operations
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
    def create(national_id, first_name, last_name, date_of_birth, gender, phone_number=None):
        """
        Create a new patient record

        Args:
            national_id: Patient's national ID number
            first_name: Patient's first name
            last_name: Patient's last name
            date_of_birth: Patient's date of birth (YYYY-MM-DD)
            gender: Patient's gender
            phone_number: Optional phone number

        Returns:
            Patient ID if successful, None otherwise
        """
        try:
            # Calculate age
            age = Patient.calculate_age(date_of_birth)

            # Generate QR code data
            qr_code_data = Patient.generate_qr_code(national_id)

            query = """
                INSERT INTO patients (national_id, first_name, last_name, date_of_birth,
                                    age, gender, phone_number, qr_code_data, current_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Registered')
                RETURNING patient_id
            """
            params = (national_id, first_name, last_name, date_of_birth,
                     age, gender, phone_number, qr_code_data)

            result = execute_query(query, params, fetch_one=True)
            if result:
                return result['patient_id']
            return None

        except Exception as e:
            logger.error(f"Error creating patient: {e}")
            raise

    @staticmethod
    def get_by_id(patient_id):
        """Get patient by ID"""
        query = "SELECT * FROM patients WHERE patient_id = %s"
        return execute_query(query, (patient_id,), fetch_one=True)

    @staticmethod
    def get_by_national_id(national_id):
        """Get patient by national ID"""
        query = "SELECT * FROM patients WHERE national_id = %s"
        return execute_query(query, (national_id,), fetch_one=True)

    @staticmethod
    def get_by_qr_code(qr_code_data):
        """Get patient by QR code"""
        query = "SELECT * FROM patients WHERE qr_code_data = %s"
        return execute_query(query, (qr_code_data,), fetch_one=True)

    @staticmethod
    def search(search_term):
        """
        Search patients by name, national ID, or QR code

        Args:
            search_term: Search string

        Returns:
            List of matching patients
        """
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
        return execute_query(query, (search_pattern, search_pattern, search_pattern, search_pattern))

    @staticmethod
    def update_status(patient_id, new_status):
        """Update patient's current status"""
        query = "UPDATE patients SET current_status = %s WHERE patient_id = %s"
        execute_query(query, (new_status, patient_id), fetch=False)

    @staticmethod
    def get_history(patient_id):
        """
        Get patient's complete medical history including prescriptions and ultrasound results

        Args:
            patient_id: Patient ID

        Returns:
            Dictionary with patient info, prescriptions, and ultrasound results
        """
        # Get patient info
        patient = Patient.get_by_id(patient_id)
        if not patient:
            return None

        # Get prescriptions with doctor info and items
        prescriptions_query = """
            SELECT p.prescription_id, p.chief_complaint, p.diagnosis, p.notes,
                   p.created_at, d.doctor_name, d.specialty,
                   COALESCE(
                       json_agg(
                           json_build_object(
                               'medicine_name', m.medicine_name,
                               'quantity', pi.quantity,
                               'dosage', pi.dosage,
                               'frequency', pi.frequency,
                               'duration', pi.duration
                           ) ORDER BY pi.item_id
                       ) FILTER (WHERE pi.item_id IS NOT NULL),
                       '[]'
                   ) as items
            FROM prescriptions p
            JOIN doctors d ON p.doctor_id = d.doctor_id
            LEFT JOIN prescription_items pi ON p.prescription_id = pi.prescription_id
            LEFT JOIN medicines m ON pi.medicine_id = m.medicine_id
            WHERE p.patient_id = %s
            GROUP BY p.prescription_id, d.doctor_name, d.specialty
            ORDER BY p.created_at DESC
        """
        prescriptions = execute_query(prescriptions_query, (patient_id,))

        # Get ultrasound results
        ultrasound_query = """
            SELECT ur.*, r.room_number
            FROM ultrasound_results ur
            LEFT JOIN ultrasound_rooms r ON ur.room_id = r.room_id
            WHERE ur.patient_id = %s
            ORDER BY ur.performed_at DESC
        """
        ultrasound_results = execute_query(ultrasound_query, (patient_id,))

        return {
            'patient': patient,
            'prescriptions': prescriptions or [],
            'ultrasound_results': ultrasound_results or []
        }

    @staticmethod
    def get_count_today():
        """Get count of patients registered today"""
        query = """
            SELECT COUNT(*) as count
            FROM patients
            WHERE DATE(created_at) = CURRENT_DATE
        """
        result = execute_query(query, fetch_one=True)
        return result['count'] if result else 0

    @staticmethod
    def get_all_today():
        """Get all patients registered today"""
        query = """
            SELECT * FROM patients
            WHERE DATE(created_at) = CURRENT_DATE
            ORDER BY created_at DESC
        """
        return execute_query(query)
