"""
Ultrasound interface API routes
"""
from flask import Blueprint, request, jsonify
from models.medicine import UltrasoundResult
from models.queue import Queue
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)

ultrasound_bp = Blueprint('ultrasound', __name__)


@ultrasound_bp.route('/api/ultrasound-rooms', methods=['GET'])
def get_ultrasound_rooms():
    """Get all active ultrasound rooms"""
    try:
        query = "SELECT * FROM ultrasound_rooms WHERE is_active = TRUE ORDER BY room_number"
        rooms = execute_query(query)

        return jsonify({
            'success': True,
            'rooms': [dict(r) for r in rooms] if rooms else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting ultrasound rooms: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@ultrasound_bp.route('/api/ultrasound-queue', methods=['GET'])
def get_ultrasound_queue():
    """
    Get ultrasound patient queue

    Query params:
        room_id: Optional room ID filter
    """
    try:
        room_id = request.args.get('room_id', type=int)

        queue = Queue.get_ultrasound_queue(room_id)

        return jsonify({
            'success': True,
            'queue': [dict(q) for q in queue] if queue else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting ultrasound queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@ultrasound_bp.route('/api/ultrasound/create', methods=['POST'])
def create_ultrasound_result():
    """
    Create ultrasound result

    Request JSON:
    {
        "patient_id": 1,
        "room_id": 1,
        "findings": "Normal liver, kidneys, and gallbladder",
        "technician_notes": "Patient cooperative",
        "image_url": "optional_url"
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ['patient_id', 'room_id', 'findings']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        result_id = UltrasoundResult.create(
            patient_id=data['patient_id'],
            room_id=data['room_id'],
            findings=data['findings'],
            technician_notes=data.get('technician_notes'),
            image_url=data.get('image_url')
        )

        return jsonify({
            'success': True,
            'result_id': result_id,
            'message': 'Ultrasound result created'
        }), 201

    except Exception as e:
        logger.error(f"Error creating ultrasound result: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@ultrasound_bp.route('/api/ultrasound/<int:result_id>', methods=['PUT'])
def update_ultrasound_result(result_id):
    """
    Update ultrasound result

    Request JSON:
    {
        "findings": "Updated findings",
        "technician_notes": "Updated notes",
        "image_url": "optional_url"
    }
    """
    try:
        data = request.get_json()

        if 'findings' not in data:
            return jsonify({'success': False, 'error': 'Findings required'}), 400

        UltrasoundResult.update(
            result_id=result_id,
            findings=data['findings'],
            technician_notes=data.get('technician_notes'),
            image_url=data.get('image_url')
        )

        return jsonify({
            'success': True,
            'message': 'Ultrasound result updated'
        }), 200

    except Exception as e:
        logger.error(f"Error updating ultrasound result: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@ultrasound_bp.route('/api/ultrasound/<int:patient_id>/complete', methods=['POST'])
def complete_ultrasound(patient_id):
    """
    Mark ultrasound as complete and send patient to doctor queue

    This will:
    1. Mark the ultrasound queue item as completed
    2. Automatically assign patient to a doctor
    """
    try:
        # Find the ultrasound queue entry for this patient
        queue_query = """
            SELECT queue_id FROM patient_queue
            WHERE patient_id = %s
            AND queue_type = 'Ultrasound'
            AND status IN ('Waiting', 'In Progress')
            AND DATE(created_at) = CURRENT_DATE
            LIMIT 1
        """
        queue_result = execute_query(queue_query, (patient_id,), fetch_one=True)

        if not queue_result:
            return jsonify({'success': False, 'error': 'No active ultrasound queue entry found'}), 404

        # Update queue status to completed (this will auto-assign to doctor)
        Queue.update_status(queue_result['queue_id'], 'Completed')

        return jsonify({
            'success': True,
            'message': 'Ultrasound completed. Patient sent to doctor queue.'
        }), 200

    except Exception as e:
        logger.error(f"Error completing ultrasound: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
