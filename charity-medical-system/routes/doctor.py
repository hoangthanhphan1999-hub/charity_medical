"""
Doctor interface API routes
"""
from flask import Blueprint, request, jsonify
from models.prescription import Prescription
from models.medicine import Medicine, UltrasoundResult
from models.queue import Queue
from models.patient import Patient
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)

doctor_bp = Blueprint('doctor', __name__)


@doctor_bp.route('/api/doctors', methods=['GET'])
def get_doctors():
    """Get all active doctors"""
    try:
        query = "SELECT * FROM doctors WHERE is_active = TRUE ORDER BY doctor_name"
        doctors = execute_query(query)

        return jsonify({
            'success': True,
            'doctors': [dict(d) for d in doctors] if doctors else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting doctors: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/doctor-queue', methods=['GET'])
def get_doctor_queue():
    """
    Get doctor's patient queue

    Query params:
        doctor_id: Optional doctor ID filter
    """
    try:
        doctor_id = request.args.get('doctor_id', type=int)

        queue = Queue.get_doctor_queue(doctor_id)

        return jsonify({
            'success': True,
            'queue': [dict(q) for q in queue] if queue else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting doctor queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/medicines', methods=['GET'])
def get_medicines():
    """Get all available medicines"""
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        medicines = Medicine.get_all(active_only=active_only)

        return jsonify({
            'success': True,
            'medicines': [dict(m) for m in medicines] if medicines else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/patient/<int:patient_id>/ultrasound', methods=['GET'])
def get_patient_ultrasound(patient_id):
    """Get patient's ultrasound results"""
    try:
        results = UltrasoundResult.get_by_patient(patient_id)

        return jsonify({
            'success': True,
            'results': [dict(r) for r in results] if results else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting ultrasound results: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/prescription/create', methods=['POST'])
def create_prescription():
    """
    Create a new prescription

    Request JSON:
    {
        "patient_id": 1,
        "doctor_id": 1,
        "chief_complaint": "Headache and fever",
        "diagnosis": "Common cold",
        "notes": "Rest and hydration",
        "items": [
            {
                "medicine_id": 1,
                "quantity": 10,
                "dosage": "500mg",
                "frequency": "3 times daily",
                "duration": "3 days"
            }
        ]
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ['patient_id', 'doctor_id', 'diagnosis', 'items']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        if not data['items'] or len(data['items']) == 0:
            return jsonify({'success': False, 'error': 'At least one prescription item required'}), 400

        # Create prescription
        prescription_id = Prescription.create(
            patient_id=data['patient_id'],
            doctor_id=data['doctor_id'],
            chief_complaint=data.get('chief_complaint', ''),
            diagnosis=data['diagnosis'],
            notes=data.get('notes', ''),
            prescription_items=data['items']
        )

        # Mark doctor queue as completed for this patient
        queue_query = """
            UPDATE patient_queue
            SET status = 'Completed'
            WHERE patient_id = %s
            AND queue_type = 'Doctor'
            AND status IN ('Waiting', 'In Progress')
            AND DATE(created_at) = CURRENT_DATE
        """
        execute_query(queue_query, (data['patient_id'],), fetch=False)

        return jsonify({
            'success': True,
            'prescription_id': prescription_id,
            'message': 'Prescription created and sent to pharmacy'
        }), 201

    except ValueError as ve:
        logger.error(f"Validation error creating prescription: {ve}")
        return jsonify({'success': False, 'error': str(ve)}), 400

    except Exception as e:
        logger.error(f"Error creating prescription: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/prescription/<int:prescription_id>', methods=['GET'])
def get_prescription(prescription_id):
    """Get prescription details"""
    try:
        prescription = Prescription.get_by_id(prescription_id)

        if not prescription:
            return jsonify({'success': False, 'error': 'Prescription not found'}), 404

        return jsonify({
            'success': True,
            'prescription': dict(prescription)
        }), 200

    except Exception as e:
        logger.error(f"Error getting prescription: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/queue/<int:queue_id>/status', methods=['PUT'])
def update_queue_status(queue_id):
    """
    Update queue status

    Request JSON:
    {
        "status": "In Progress" | "Completed" | "Waiting"
    }
    """
    try:
        data = request.get_json()

        if 'status' not in data:
            return jsonify({'success': False, 'error': 'Status required'}), 400

        allowed_statuses = ['Waiting', 'In Progress', 'Completed']
        if data['status'] not in allowed_statuses:
            return jsonify({'success': False, 'error': f'Invalid status. Must be one of: {allowed_statuses}'}), 400

        Queue.update_status(queue_id, data['status'])

        return jsonify({
            'success': True,
            'message': 'Queue status updated'
        }), 200

    except Exception as e:
        logger.error(f"Error updating queue status: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
