"""
Patient management API routes
"""
from flask import Blueprint, request, jsonify
from models.patient import Patient
from models.queue import Queue
import logging

logger = logging.getLogger(__name__)

patient_bp = Blueprint('patient', __name__)


@patient_bp.route('/api/register-patient', methods=['POST'])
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

    Response JSON:
    {
        "success": true,
        "patient_id": 1,
        "queue_type": "Doctor",
        "queue_number": 5,
        "message": "Patient registered successfully"
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ['national_id', 'first_name', 'last_name', 'date_of_birth', 'gender']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        # Check if patient already exists
        existing_patient = Patient.get_by_national_id(data['national_id'])
        if existing_patient:
            # Patient exists, just add to queue based on age
            patient_id = existing_patient['patient_id']
            age = existing_patient['age']
            message = "Patient already registered. Added to queue."
        else:
            # Create new patient
            patient_id = Patient.create(
                national_id=data['national_id'],
                first_name=data['first_name'],
                last_name=data['last_name'],
                date_of_birth=data['date_of_birth'],
                gender=data['gender'],
                phone_number=data.get('phone_number')
            )

            if not patient_id:
                return jsonify({'success': False, 'error': 'Failed to create patient'}), 500

            # Get the created patient to get the age
            patient = Patient.get_by_id(patient_id)
            age = patient['age']
            message = "Patient registered successfully"

        # Route patient to appropriate queue based on age
        queue_id = Queue.route_patient_by_age(patient_id, age)

        # Get queue info
        from models.database import execute_query
        queue_info = execute_query(
            "SELECT queue_type, queue_number, assigned_doctor_id, assigned_room_id FROM patient_queue WHERE queue_id = %s",
            (queue_id,),
            fetch_one=True
        )

        return jsonify({
            'success': True,
            'patient_id': patient_id,
            'age': age,
            'queue_type': queue_info['queue_type'],
            'queue_number': queue_info['queue_number'],
            'assigned_doctor_id': queue_info['assigned_doctor_id'],
            'assigned_room_id': queue_info['assigned_room_id'],
            'message': message
        }), 201

    except Exception as e:
        logger.error(f"Error registering patient: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/patient/<int:patient_id>', methods=['GET'])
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
def search_patient():
    """
    Search for patients by name, national ID, or QR code

    Query params:
        q: Search query string
    """
    try:
        search_query = request.args.get('q', '')

        if not search_query:
            return jsonify({'success': False, 'error': 'Search query required'}), 400

        # First try exact QR code match
        patient = Patient.get_by_qr_code(search_query)
        if patient:
            return jsonify({
                'success': True,
                'patients': [dict(patient)]
            }), 200

        # Try national ID match
        patient = Patient.get_by_national_id(search_query)
        if patient:
            return jsonify({
                'success': True,
                'patients': [dict(patient)]
            }), 200

        # Otherwise do general search
        patients = Patient.search(search_query)

        return jsonify({
            'success': True,
            'patients': [dict(p) for p in patients] if patients else []
        }), 200

    except Exception as e:
        logger.error(f"Error searching patients: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@patient_bp.route('/api/patient/<int:patient_id>/history', methods=['GET'])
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
def get_patients_today():
    """Get all patients registered today"""
    try:
        patients = Patient.get_all_today()

        return jsonify({
            'success': True,
            'count': len(patients) if patients else 0,
            'patients': [dict(p) for p in patients] if patients else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting today's patients: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
