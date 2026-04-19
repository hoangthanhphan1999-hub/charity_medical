"""
Patient management API routes
Updated for multi-event support
"""
from flask import Blueprint, request, jsonify
from models.patient import Patient
from models.queue import Queue
from models.database import get_db_connection, close_db_connection, execute_query
from utils.auth import login_required, role_required
from utils.event import get_user_event_id
import psycopg2
import logging

logger = logging.getLogger(__name__)

patient_bp = Blueprint('patient', __name__)


@patient_bp.route('/api/register-patient', methods=['POST'])
@login_required
@role_required('receptionist', 'admin')
def register_patient():
    """
    Register a new patient

    Request JSON:
    {
        "national_id": "1234567890",
        "first_name": "John",
        "last_name": "Smith",
        "date_of_birth": "1995-03-15",
        "gender": "Male",
        "phone_number": "555-1234"  # Optional
    }

    Race-condition safe: uses a serializable transaction so two simultaneous
    registrations of the same national_id+event_id cannot both succeed.
    """
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ['national_id', 'first_name', 'last_name', 'date_of_birth', 'gender']
        for field in required_fields:
            if not data or field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        national_id = data['national_id'].strip()
        if not national_id:
            return jsonify({'success': False, 'error': 'national_id cannot be empty'}), 400

        # Get event context
        event_id = get_user_event_id()

        conn = get_db_connection()
        conn.autocommit = False
        try:
            # SERIALIZABLE isolation prevents two concurrent registrations of the
            # same patient from both passing the existence check simultaneously.
            conn.set_isolation_level(psycopg2.extensions.ISOLATION_LEVEL_SERIALIZABLE)
            cursor = conn.cursor()

            # Lock any existing record for this national_id+event to prevent duplicates
            cursor.execute(
                """SELECT patient_id, age FROM patients
                   WHERE national_id = %s AND event_id = %s
                   FOR UPDATE""",
                (national_id, event_id)
            )
            existing = cursor.fetchone()

            if existing:
                patient_id = existing['patient_id']
                age = existing['age']
                message = "Patient already registered at this event. Added to queue."
                returning = True
            else:
                # Determine if this patient exists in the master registry
                cursor.execute(
                    "SELECT master_patient_id FROM master_patients WHERE national_id = %s",
                    (national_id,)
                )
                master = cursor.fetchone()
                returning = master is not None

                age = Patient.calculate_age(data['date_of_birth'])
                qr_code_data = Patient.generate_qr_code(national_id)

                if master:
                    master_id = master['master_patient_id']
                    # Update demographics in case they changed
                    cursor.execute(
                        """UPDATE master_patients
                           SET first_name = %s, last_name = %s, date_of_birth = %s,
                               age = %s, gender = %s,
                               phone_number = COALESCE(%s, phone_number)
                           WHERE master_patient_id = %s""",
                        (data['first_name'], data['last_name'], data['date_of_birth'],
                         age, data['gender'], data.get('phone_number'), master_id)
                    )
                else:
                    cursor.execute(
                        """INSERT INTO master_patients
                               (national_id, first_name, last_name, date_of_birth,
                                age, gender, phone_number)
                           VALUES (%s, %s, %s, %s, %s, %s, %s)
                           RETURNING master_patient_id""",
                        (national_id, data['first_name'], data['last_name'],
                         data['date_of_birth'], age, data['gender'], data.get('phone_number'))
                    )
                    master_id = cursor.fetchone()['master_patient_id']

                cursor.execute(
                    """INSERT INTO patients
                           (national_id, first_name, last_name, date_of_birth, age,
                            gender, phone_number, qr_code_data, current_status,
                            event_id, master_patient_id)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Registered', %s, %s)
                       RETURNING patient_id""",
                    (national_id, data['first_name'], data['last_name'],
                     data['date_of_birth'], age, data['gender'],
                     data.get('phone_number'), qr_code_data, event_id, master_id)
                )
                patient_id = cursor.fetchone()['patient_id']
                message = "Returning patient registered for this event" if returning else "Patient registered successfully"

            conn.commit()
            cursor.close()

        except psycopg2.IntegrityError:
            # Unique constraint violation — another request registered this patient
            # just before us. Fetch and return the existing record.
            conn.rollback()
            conn.autocommit = True
            existing = Patient.get_by_national_id(national_id, event_id=event_id)
            if not existing:
                close_db_connection(conn)
                return jsonify({'success': False, 'error': 'Registration conflict, please retry'}), 409
            patient_id = existing['patient_id']
            age = existing['age']
            message = "Patient already registered at this event."
            returning = True
        finally:
            close_db_connection(conn)

        # Route patient to appropriate queue based on age
        queue_id = Queue.route_patient_by_age(patient_id, age, event_id=event_id)

        queue_info = execute_query(
            "SELECT queue_type, queue_number, assigned_doctor_id, assigned_room_id FROM patient_queue WHERE queue_id = %s",
            (queue_id,),
            fetch_one=True
        )

        return jsonify({
            'success': True,
            'patient_id': patient_id,
            'age': age,
            'returning_patient': returning,
            'queue_type': queue_info['queue_type'],
            'queue_number': queue_info['queue_number'],
            'assigned_doctor_id': queue_info['assigned_doctor_id'],
            'assigned_room_id': queue_info['assigned_room_id'],
            'message': message
        }), 201

    except Exception as e:
        logger.error(f"Error registering patient: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/patient/<int:patient_id>', methods=['GET'])
@login_required
def get_patient(patient_id):
    """Get patient details by ID"""
    try:
        patient = Patient.get_by_id(patient_id)

        if not patient:
            return jsonify({'success': False, 'error': 'Patient not found'}), 404

        return jsonify({
            'success': True,
            'patient': dict(patient)
        }), 200

    except Exception as e:
        logger.error(f"Error getting patient: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/search-patient', methods=['GET'])
@login_required
def search_patient():
    """
    Search for patients by name, national ID, or QR code

    Query params:
        q: Search query string
    """
    try:
        search_query = request.args.get('q', '')
        event_id = get_user_event_id()

        if not search_query:
            return jsonify({'success': False, 'error': 'Search query required'}), 400

        # First try exact QR code match (event-scoped)
        patient = Patient.get_by_qr_code(search_query, event_id=event_id)
        if patient:
            return jsonify({
                'success': True,
                'patients': [dict(patient)]
            }), 200

        # Try national ID match (event-scoped)
        patient = Patient.get_by_national_id(search_query, event_id=event_id)
        if patient:
            return jsonify({
                'success': True,
                'patients': [dict(patient)]
            }), 200

        # Otherwise do general search (event-scoped)
        patients = Patient.search(search_query, event_id=event_id)

        return jsonify({
            'success': True,
            'patients': [dict(p) for p in patients] if patients else []
        }), 200

    except Exception as e:
        logger.error(f"Error searching patients: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/patient/<int:patient_id>/history', methods=['GET'])
@login_required
def get_patient_history(patient_id):
    """Get patient's medical history including prescriptions and ultrasound results"""
    try:
        history = Patient.get_history(patient_id)

        if not history:
            return jsonify({'success': False, 'error': 'Patient not found'}), 404

        return jsonify({
            'success': True,
            'history': history
        }), 200

    except Exception as e:
        logger.error(f"Error getting patient history: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/patients/today', methods=['GET'])
@login_required
def get_patients_today():
    """Get all patients registered today or for current event"""
    try:
        event_id = get_user_event_id()
        patients = Patient.get_all_today(event_id=event_id)

        return jsonify({
            'success': True,
            'count': len(patients) if patients else 0,
            'patients': [dict(p) for p in patients] if patients else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting today's patients: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
