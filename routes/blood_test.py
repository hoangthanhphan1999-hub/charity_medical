"""
Blood Test Interface API Routes
"""
from flask import Blueprint, request, jsonify, session
from models.blood_test import BloodTestOrder, BloodTestResult, BloodTestType
from models.patient import Patient
from models.database import execute_query
from utils.auth import login_required, role_required, log_activity
from utils.event import get_user_event_id
import logging
import json

logger = logging.getLogger(__name__)

blood_test_bp = Blueprint('blood_test', __name__)


@blood_test_bp.route('/api/blood-test/order', methods=['POST'])
@login_required
@role_required('doctor', 'admin')
def create_blood_test_order():
    """
    Create a blood test order from doctor

    Request JSON:
    {
        "patient_id": 1,
        "test_types": ["CBC", "Metabolic Panel"],
        "priority": "Normal",  // Normal, Urgent, STAT
        "notes": "Patient has fever"
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        if 'patient_id' not in data or 'test_types' not in data:
            return jsonify({'success': False, 'error': 'patient_id and test_types required'}), 400

        # Auto-fill doctor_id for doctor role
        if session.get('role') == 'doctor':
            doctor_id = session.get('doctor_id')
            if not doctor_id:
                return jsonify({
                    'success': False,
                    'error': 'Doctor account not linked to a doctor record. Contact admin.'
                }), 403
        else:
            doctor_id = data.get('doctor_id')
            if not doctor_id:
                return jsonify({'success': False, 'error': 'doctor_id required for admin'}), 400

        event_id = get_user_event_id()

        # Create blood test order
        order_id = BloodTestOrder.create(
            patient_id=data['patient_id'],
            ordered_by_doctor_id=doctor_id,
            test_types=data['test_types'],
            priority=data.get('priority', 'Normal'),
            notes=data.get('notes', ''),
            ordered_by_user_id=session.get('user_id'),
            event_id=event_id
        )

        # Remove patient from doctor queue first
        remove_from_doctor_queue = """
            DELETE FROM patient_queue
            WHERE patient_id = %s AND queue_type = 'Doctor'
        """
        execute_query(remove_from_doctor_queue, (data['patient_id'],), fetch=False)

        # Add patient to blood test queue
        from models.queue import Queue
        queue_number = Queue.get_next_queue_number('Blood Test', event_id)
        queue_query = """
            INSERT INTO patient_queue (patient_id, queue_type, queue_number, status, event_id)
            VALUES (%s, 'Blood Test', %s, 'Waiting', %s)
        """
        execute_query(queue_query, (data['patient_id'], queue_number, event_id), fetch=False)

        # Log activity
        log_activity('blood_test_ordered', 'blood_test_order', order_id,
                    f"Ordered blood test for patient {data['patient_id']}: {', '.join(data['test_types'])}")

        return jsonify({
            'success': True,
            'order_id': order_id,
            'message': 'Blood test order created and patient added to blood test queue'
        }), 201

    except Exception as e:
        logger.error(f"Error creating blood test order: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/queue', methods=['GET'])
@login_required
@role_required('blood_test_tech', 'admin')
def get_blood_test_queue():
    """Get pending blood test orders (queue for blood test technician)"""
    try:
        event_id = get_user_event_id()
        orders = BloodTestOrder.get_pending(event_id=event_id)

        return jsonify({
            'success': True,
            'queue': [dict(o) for o in orders] if orders else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting blood test queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/order/<int:order_id>', methods=['GET'])
@login_required
def get_blood_test_order(order_id):
    """Get blood test order details"""
    try:
        order = BloodTestOrder.get_by_id(order_id)

        if not order:
            return jsonify({'success': False, 'error': 'Order not found'}), 404

        # Get results if available
        results = BloodTestResult.get_by_order(order_id)

        return jsonify({
            'success': True,
            'order': dict(order),
            'results': [dict(r) for r in results] if results else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting blood test order: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/patient/<int:patient_id>', methods=['GET'])
@login_required
def get_patient_blood_tests(patient_id):
    """Get all blood test orders and results for a patient"""
    try:
        orders = BloodTestOrder.get_by_patient(patient_id)
        results = BloodTestResult.get_by_patient(patient_id)

        return jsonify({
            'success': True,
            'orders': [dict(o) for o in orders] if orders else [],
            'results': [dict(r) for r in results] if results else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting patient blood tests: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/order/<int:order_id>/status', methods=['PUT'])
@login_required
@role_required('blood_test_tech', 'admin')
def update_order_status(order_id):
    """
    Update blood test order status

    Request JSON:
    {
        "status": "In Progress" | "Completed" | "Cancelled"
    }
    """
    try:
        data = request.get_json()

        if 'status' not in data:
            return jsonify({'success': False, 'error': 'Status required'}), 400

        allowed_statuses = ['Pending', 'In Progress', 'Completed', 'Cancelled']
        if data['status'] not in allowed_statuses:
            return jsonify({'success': False, 'error': f'Invalid status'}), 400

        BloodTestOrder.update_status(order_id, data['status'])

        # If completed, close the blood test queue entry and route patient
        # back to the doctor who originally ordered the test.
        if data['status'] == 'Completed':
            order = BloodTestOrder.get_by_id(order_id)
            if order:
                bt_event_id = get_user_event_id()

                # Mark the blood test queue entry as completed
                if bt_event_id:
                    execute_query(
                        """UPDATE patient_queue
                           SET status = 'Completed', updated_at = CURRENT_TIMESTAMP
                           WHERE patient_id = %s
                             AND queue_type = 'Blood Test'
                             AND status IN ('Waiting', 'In Progress')
                             AND event_id = %s""",
                        (order['patient_id'], bt_event_id), fetch=False
                    )
                else:
                    execute_query(
                        """UPDATE patient_queue
                           SET status = 'Completed', updated_at = CURRENT_TIMESTAMP
                           WHERE patient_id = %s
                             AND queue_type = 'Blood Test'
                             AND status IN ('Waiting', 'In Progress')
                             AND DATE(created_at) = CURRENT_DATE""",
                        (order['patient_id'],), fetch=False
                    )

                # Route patient back to the ordering doctor's table so they can
                # review results and write a prescription.
                from models.queue import Queue
                ordering_doctor_id = order.get('ordered_by_doctor_id')
                queue_number = Queue.get_next_queue_number('Doctor', bt_event_id)

                # Try to find the doctor's assigned table in this event
                table_id = None
                if ordering_doctor_id and bt_event_id:
                    table_row = execute_query(
                        """SELECT table_id FROM event_doctor_tables
                           WHERE assigned_doctor_id = %s
                             AND event_id = %s
                             AND is_active = TRUE
                           LIMIT 1""",
                        (ordering_doctor_id, bt_event_id), fetch_one=True
                    )
                    if table_row:
                        table_id = table_row['table_id']

                execute_query(
                    """INSERT INTO patient_queue
                           (patient_id, queue_type, queue_number, status,
                            assigned_doctor_id, assigned_table_id, event_id)
                       VALUES (%s, 'Doctor', %s, 'Waiting', %s, %s, %s)""",
                    (order['patient_id'], queue_number,
                     ordering_doctor_id, table_id, bt_event_id),
                    fetch=False
                )

                Patient.update_status(order['patient_id'], 'In Doctor Queue')

                logger.info(
                    f"Patient {order['patient_id']} returned to doctor queue "
                    f"(doctor={ordering_doctor_id}, table={table_id}) after blood test #{order_id}"
                )

        log_activity('blood_test_status_updated', 'blood_test_order', order_id,
                    f"Updated status to {data['status']}")

        return jsonify({
            'success': True,
            'message': 'Order status updated'
        }), 200

    except Exception as e:
        logger.error(f"Error updating order status: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/result', methods=['POST'])
@login_required
@role_required('blood_test_tech', 'admin')
def add_blood_test_result():
    """
    Add blood test result

    Request JSON:
    {
        "order_id": 1,
        "patient_id": 1,
        "test_type": "CBC",
        "test_name": "White Blood Cell Count",
        "result_value": "7.5",
        "unit": "10^9/L",
        "reference_range": "4.5-11.0",
        "is_abnormal": false,
        "notes": ""
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        required_fields = ['order_id', 'patient_id', 'test_type', 'test_name', 'result_value']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        event_id = get_user_event_id()
        result_id = BloodTestResult.create(
            order_id=data['order_id'],
            patient_id=data['patient_id'],
            test_type=data['test_type'],
            test_name=data['test_name'],
            result_value=data['result_value'],
            unit=data.get('unit', ''),
            reference_range=data.get('reference_range', ''),
            is_abnormal=data.get('is_abnormal', False),
            performed_by_user_id=session.get('user_id'),
            notes=data.get('notes', ''),
            event_id=event_id
        )

        log_activity('blood_test_result_added', 'blood_test_result', result_id,
                    f"Added result for {data['test_name']}")

        return jsonify({
            'success': True,
            'result_id': result_id,
            'message': 'Blood test result added'
        }), 201

    except Exception as e:
        logger.error(f"Error adding blood test result: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@blood_test_bp.route('/api/blood-test/types', methods=['GET'])
@login_required
def get_blood_test_types():
    """Get available blood test types"""
    try:
        test_types = BloodTestType.get_all()
        categories = BloodTestType.get_categories()

        return jsonify({
            'success': True,
            'test_types': [dict(t) for t in test_types] if test_types else [],
            'categories': categories
        }), 200

    except Exception as e:
        logger.error(f"Error getting blood test types: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
