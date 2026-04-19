"""
Doctor interface API routes
Updated for multi-event support
"""
from flask import Blueprint, request, jsonify, session
from models.prescription import Prescription
from models.medicine import Medicine, UltrasoundResult
from models.queue import Queue
from models.patient import Patient
from models.database import execute_query
from utils.auth import login_required, role_required, log_activity
from utils.event import get_user_event_id
import logging

logger = logging.getLogger(__name__)

doctor_bp = Blueprint('doctor', __name__)


@doctor_bp.route('/api/doctors', methods=['GET'])
@login_required
def get_doctors():
    """Get all active doctors, optionally filtered by event"""
    try:
        event_id = get_user_event_id()

        if event_id:
            query = """
                SELECT d.* FROM doctors d
                JOIN event_doctors ed ON d.doctor_id = ed.doctor_id
                WHERE ed.event_id = %s AND ed.is_active = TRUE
                ORDER BY d.doctor_name
            """
            doctors = execute_query(query, (event_id,))
        else:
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
@login_required
@role_required('doctor', 'admin')
def get_doctor_queue():
    """
    Get doctor's patient queue

    For doctor role: automatically filters to their table or doctor_id
    For admin role: can specify table_id, doctor_id or see all

    Query params:
        table_id: Filter by table ID
        doctor_id: Filter by doctor ID (admin only)
    """
    try:
        table_id = request.args.get('table_id', type=int)
        event_id = get_user_event_id()

        # If user is a doctor (not admin), force their own doctor_id or table
        if session.get('role') == 'doctor':
            doctor_id = session.get('doctor_id')
            if not doctor_id and not table_id:
                return jsonify({
                    'success': False,
                    'error': 'Doctor account not linked to a doctor record. Contact admin.'
                }), 403
        else:
            # Admin can specify doctor_id or see all
            doctor_id = request.args.get('doctor_id', type=int)

        queue = Queue.get_doctor_queue(doctor_id=doctor_id, table_id=table_id, event_id=event_id)

        return jsonify({
            'success': True,
            'queue': [dict(q) for q in queue] if queue else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting doctor queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/doctor-tables', methods=['GET'])
@login_required
def get_doctor_tables():
    """Get all active doctor tables for current event"""
    try:
        event_id = get_user_event_id()
        tables = Queue.get_doctor_tables(event_id=event_id)

        # Find the table assigned to the current doctor
        my_table_id = None
        doctor_id = session.get('doctor_id')
        if doctor_id and tables:
            for t in tables:
                t_dict = dict(t)
                if t_dict.get('assigned_doctor_id') == doctor_id or t_dict.get('event_doctor_id') == doctor_id:
                    my_table_id = t_dict['table_id']
                    break

        return jsonify({
            'success': True,
            'tables': [dict(t) for t in tables] if tables else [],
            'my_table_id': my_table_id
        }), 200

    except Exception as e:
        logger.error(f"Error getting doctor tables: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/medicines', methods=['GET'])
@login_required
@role_required('doctor', 'admin', 'pharmacist')
def get_medicines():
    """
    Get medicines list (event-scoped if event is active)

    For doctors: Shows AVAILABLE stock (total - reserved)
    For pharmacists: Shows FULL details (total, reserved, available)

    Query params:
        active_only: Only show medicines with stock > 0 (default true)
        search: Optional search term
    """
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        search_term = request.args.get('search', '').strip()
        role = session.get('role', 'doctor')
        event_id = get_user_event_id()

        # Check if reservation system is available
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'medicines' AND column_name = 'reserved_quantity'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        # Check if event uses an org's cabinet
        org_id = None
        if event_id:
            from utils.event import get_event_org_id
            org_id = get_event_org_id(event_id)

        if org_id:
            # Org-backed event: query from org_medicines
            stock_table = "org_medicines"
            stock_alias = "om"
            id_col = "org_id"
            id_val = org_id
        elif event_id:
            # Event without org: query from event_medicines
            stock_table = "event_medicines"
            stock_alias = "om"
            id_col = "event_id"
            id_val = event_id
        else:
            stock_table = None

        if stock_table:
            # Scoped query (org or event)
            if search_term:
                query = f"""
                    SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                           {stock_alias}.stock_quantity, {stock_alias}.reserved_quantity,
                           ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) AS available_quantity,
                           CASE
                               WHEN {stock_alias}.stock_quantity = 0 THEN 'Out of Stock'
                               WHEN ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) <= 0 THEN 'All Reserved'
                               WHEN ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) < 50 THEN 'Low Stock'
                               ELSE 'Available'
                           END AS stock_status
                    FROM {stock_table} {stock_alias}
                    JOIN medicines m ON {stock_alias}.medicine_id = m.medicine_id
                    WHERE {stock_alias}.{id_col} = %s AND {stock_alias}.is_active = TRUE
                      AND m.medicine_name ILIKE %s
                    ORDER BY m.medicine_name
                    LIMIT 100
                """
                medicines = execute_query(query, (id_val, f"%{search_term}%"))
            else:
                where_extra = f"AND {stock_alias}.stock_quantity > 0" if active_only else ""
                query = f"""
                    SELECT m.medicine_id, m.medicine_name, m.description, m.unit,
                           {stock_alias}.stock_quantity, {stock_alias}.reserved_quantity,
                           ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) AS available_quantity,
                           CASE
                               WHEN {stock_alias}.stock_quantity = 0 THEN 'Out of Stock'
                               WHEN ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) <= 0 THEN 'All Reserved'
                               WHEN ({stock_alias}.stock_quantity - {stock_alias}.reserved_quantity) < 50 THEN 'Low Stock'
                               ELSE 'Available'
                           END AS stock_status
                    FROM {stock_table} {stock_alias}
                    JOIN medicines m ON {stock_alias}.medicine_id = m.medicine_id
                    WHERE {stock_alias}.{id_col} = %s AND {stock_alias}.is_active = TRUE
                    {where_extra}
                    ORDER BY m.medicine_name
                """
                medicines = execute_query(query, (id_val,))
        elif has_reservation_system:
            # Global with reservation system
            if role == 'pharmacist':
                if search_term:
                    query = """
                        SELECT medicine_id, medicine_name, dosage_form, unit,
                               stock_quantity AS total_stock,
                               reserved_quantity AS reserved,
                               (stock_quantity - reserved_quantity) AS available_quantity,
                               CASE
                                   WHEN stock_quantity = 0 THEN 'Out of Stock'
                                   WHEN (stock_quantity - reserved_quantity) <= 0 THEN 'All Reserved'
                                   WHEN (stock_quantity - reserved_quantity) < 50 THEN 'Low Stock'
                                   ELSE 'Available'
                               END AS stock_status
                        FROM medicines
                        WHERE medicine_name ILIKE %s
                        ORDER BY medicine_name
                        LIMIT 100
                    """
                    medicines = execute_query(query, (f"%{search_term}%",))
                else:
                    where_clause = "WHERE stock_quantity > 0" if active_only else ""
                    query = f"""
                        SELECT medicine_id, medicine_name, dosage_form, unit,
                               stock_quantity AS total_stock,
                               reserved_quantity AS reserved,
                               (stock_quantity - reserved_quantity) AS available_quantity,
                               CASE
                                   WHEN stock_quantity = 0 THEN 'Out of Stock'
                                   WHEN (stock_quantity - reserved_quantity) <= 0 THEN 'All Reserved'
                                   WHEN (stock_quantity - reserved_quantity) < 50 THEN 'Low Stock'
                                   ELSE 'Available'
                               END AS stock_status
                        FROM medicines
                        {where_clause}
                        ORDER BY medicine_name
                    """
                    medicines = execute_query(query)
            else:
                if search_term:
                    query = """
                        SELECT medicine_id, medicine_name, dosage_form, unit,
                               (stock_quantity - reserved_quantity) AS stock_quantity,
                               CASE
                                   WHEN stock_quantity = 0 THEN 'Out of Stock'
                                   WHEN (stock_quantity - reserved_quantity) <= 0 THEN 'Unavailable'
                                   WHEN (stock_quantity - reserved_quantity) < 20 THEN 'Low Stock'
                                   ELSE 'Available'
                               END AS availability_status
                        FROM medicines
                        WHERE medicine_name ILIKE %s
                          AND (stock_quantity - reserved_quantity) > 0
                        ORDER BY medicine_name
                        LIMIT 100
                    """
                    medicines = execute_query(query, (f"%{search_term}%",))
                else:
                    where_clause = "WHERE (stock_quantity - reserved_quantity) > 0" if active_only else ""
                    query = f"""
                        SELECT medicine_id, medicine_name, dosage_form, unit,
                               (stock_quantity - reserved_quantity) AS stock_quantity,
                               CASE
                                   WHEN stock_quantity = 0 THEN 'Out of Stock'
                                   WHEN (stock_quantity - reserved_quantity) <= 0 THEN 'Unavailable'
                                   WHEN (stock_quantity - reserved_quantity) < 20 THEN 'Low Stock'
                                   ELSE 'Available'
                               END AS availability_status
                        FROM medicines
                        {where_clause}
                        ORDER BY medicine_name
                    """
                    medicines = execute_query(query)
        else:
            medicines = Medicine.get_all(active_only=active_only)

        return jsonify({
            'success': True,
            'medicines': [dict(m) for m in medicines] if medicines else [],
            'reservation_system_active': has_reservation_system,
            'event_scoped': event_id is not None
        }), 200

    except Exception as e:
        logger.error(f"Error getting medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/patient/<int:patient_id>/ultrasound', methods=['GET'])
@login_required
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
@login_required
@role_required('doctor', 'admin')
def create_prescription():
    """
    Create a new prescription
    """
    try:
        data = request.get_json()
        event_id = get_user_event_id()

        # Auto-fill doctor_id for doctor role
        if session.get('role') == 'doctor':
            doctor_id = session.get('doctor_id')
            if not doctor_id:
                return jsonify({
                    'success': False,
                    'error': 'Doctor account not linked to a doctor record. Contact admin.'
                }), 403
            data['doctor_id'] = doctor_id

        # Validate required fields
        required_fields = ['patient_id', 'doctor_id', 'diagnosis', 'items']
        for field in required_fields:
            if field not in data:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400

        if not data['items'] or len(data['items']) == 0:
            return jsonify({'success': False, 'error': 'At least one prescription item required'}), 400

        # --- Input validation ---
        diagnosis = str(data.get('diagnosis', '')).strip()
        if len(diagnosis) < 3:
            return jsonify({'success': False, 'error': 'Diagnosis must be at least 3 characters'}), 400
        if len(diagnosis) > 1000:
            return jsonify({'success': False, 'error': 'Diagnosis too long (max 1000 characters)'}), 400
        data['diagnosis'] = diagnosis

        chief_complaint = str(data.get('chief_complaint', '')).strip()
        if len(chief_complaint) > 500:
            return jsonify({'success': False, 'error': 'Chief complaint too long (max 500 characters)'}), 400

        notes = str(data.get('notes', '')).strip()
        if len(notes) > 2000:
            return jsonify({'success': False, 'error': 'Notes too long (max 2000 characters)'}), 400

        if len(data['items']) > 20:
            return jsonify({'success': False, 'error': 'Too many prescription items (max 20)'}), 400

        for i, item in enumerate(data['items']):
            label = f"Item {i + 1}"
            if not isinstance(item.get('medicine_id'), int) or item['medicine_id'] <= 0:
                return jsonify({'success': False, 'error': f'{label}: invalid medicine_id'}), 400
            qty = item.get('quantity')
            if not isinstance(qty, int) or qty <= 0 or qty > 9999:
                return jsonify({'success': False, 'error': f'{label}: quantity must be between 1 and 9999'}), 400
            if not str(item.get('dosage', '')).strip():
                return jsonify({'success': False, 'error': f'{label}: dosage is required'}), 400
            if len(str(item.get('dosage', ''))) > 200:
                return jsonify({'success': False, 'error': f'{label}: dosage too long (max 200 characters)'}), 400
            if not str(item.get('frequency', '')).strip():
                return jsonify({'success': False, 'error': f'{label}: frequency is required'}), 400
            if len(str(item.get('frequency', ''))) > 200:
                return jsonify({'success': False, 'error': f'{label}: frequency too long (max 200 characters)'}), 400
            if not str(item.get('duration', '')).strip():
                return jsonify({'success': False, 'error': f'{label}: duration is required'}), 400
            if len(str(item.get('duration', ''))) > 100:
                return jsonify({'success': False, 'error': f'{label}: duration too long (max 100 characters)'}), 400
        # --- End validation ---

        # ── Low-stock check ──────────────────────────────────────────────────
        # Warn the doctor BEFORE saving if any prescribed medicine is running
        # low or has insufficient available stock, so they can adjust quantities
        # while the patient is still present.
        stock_warnings = []
        LOW_STOCK_THRESHOLD = 20  # flag if available drops below this after reservation

        medicine_ids = [item['medicine_id'] for item in data['items']]
        if medicine_ids and event_id:
            # Determine stock table for this event (org-scoped or event-scoped)
            from utils.event import get_event_org_id
            org_id = get_event_org_id(event_id)
            if org_id:
                stock_rows = execute_query(
                    """SELECT om.medicine_id, m.medicine_name,
                              om.stock_quantity, om.reserved_quantity,
                              (om.stock_quantity - om.reserved_quantity) AS available
                       FROM org_medicines om
                       JOIN medicines m ON om.medicine_id = m.medicine_id
                       WHERE om.org_id = %s AND om.medicine_id = ANY(%s)""",
                    (org_id, medicine_ids)
                )
            else:
                stock_rows = execute_query(
                    """SELECT em.medicine_id, m.medicine_name,
                              em.stock_quantity, em.reserved_quantity,
                              (em.stock_quantity - em.reserved_quantity) AS available
                       FROM event_medicines em
                       JOIN medicines m ON em.medicine_id = m.medicine_id
                       WHERE em.event_id = %s AND em.medicine_id = ANY(%s)""",
                    (event_id, medicine_ids)
                )
        elif medicine_ids:
            stock_rows = execute_query(
                """SELECT medicine_id, medicine_name,
                          stock_quantity, reserved_quantity,
                          (stock_quantity - reserved_quantity) AS available
                   FROM medicines WHERE medicine_id = ANY(%s)""",
                (medicine_ids,)
            )
        else:
            stock_rows = []

        stock_map = {row['medicine_id']: row for row in (stock_rows or [])}
        for item in data['items']:
            mid = item['medicine_id']
            qty = item['quantity']
            stock = stock_map.get(mid)
            if stock is None:
                stock_warnings.append(f"Medicine ID {mid}: stock information unavailable")
            elif stock['available'] < qty:
                stock_warnings.append(
                    f"{stock['medicine_name']}: only {stock['available']} available, "
                    f"prescription requires {qty}"
                )
            elif (stock['available'] - qty) < LOW_STOCK_THRESHOLD:
                stock_warnings.append(
                    f"{stock['medicine_name']}: low stock after this prescription "
                    f"({stock['available'] - qty} remaining)"
                )
        # ── End low-stock check ───────────────────────────────────────────────

        # Create prescription
        prescription_id = Prescription.create(
            patient_id=data['patient_id'],
            doctor_id=data['doctor_id'],
            chief_complaint=data.get('chief_complaint', ''),
            diagnosis=data['diagnosis'],
            notes=data.get('notes', ''),
            prescription_items=data['items'],
            event_id=event_id
        )

        # Log activity
        log_activity('prescription_created', 'prescription', prescription_id,
                    f"Created prescription for patient {data['patient_id']}")

        # Mark doctor queue as completed for this patient
        if event_id:
            queue_query = """
                UPDATE patient_queue
                SET status = 'Completed'
                WHERE patient_id = %s
                AND queue_type = 'Doctor'
                AND status IN ('Waiting', 'In Progress')
                AND event_id = %s
            """
            execute_query(queue_query, (data['patient_id'], event_id), fetch=False)
        else:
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
            'message': 'Prescription created and sent to pharmacy',
            'stock_warnings': stock_warnings if stock_warnings else None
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
@login_required
@role_required('doctor', 'ultrasound_tech', 'blood_test_tech', 'admin')
def update_queue_status(queue_id):
    """Update queue status"""
    try:
        data = request.get_json()

        if 'status' not in data:
            return jsonify({'success': False, 'error': 'Status required'}), 400

        allowed_statuses = ['Waiting', 'In Progress', 'Completed']
        if data['status'] not in allowed_statuses:
            return jsonify({'success': False, 'error': f'Invalid status. Must be one of: {allowed_statuses}'}), 400

        event_id = get_user_event_id()
        Queue.update_status(queue_id, data['status'], event_id=event_id)

        return jsonify({
            'success': True,
            'message': 'Queue status updated'
        }), 200

    except Exception as e:
        logger.error(f"Error updating queue status: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/queue/<int:queue_id>/reassign', methods=['PUT'])
@login_required
@role_required('admin')
def reassign_queue(queue_id):
    """Reassign a patient's queue entry to a different table/doctor"""
    try:
        data = request.get_json()
        new_table_id = data.get('table_id')

        if not new_table_id:
            return jsonify({'success': False, 'error': 'table_id is required'}), 400

        event_id = get_user_event_id()

        # Get the doctor assigned to the new table
        table_info = execute_query(
            """SELECT et.assigned_doctor_id, dt.table_number
               FROM event_doctor_tables et
               JOIN doctor_tables dt ON et.table_id = dt.table_id
               WHERE et.table_id = %s AND et.event_id = %s AND et.is_active = TRUE""",
            (new_table_id, event_id), fetch_one=True
        )

        if not table_info:
            return jsonify({'success': False, 'error': 'Table not found in this event'}), 404

        execute_query(
            """UPDATE patient_queue
               SET assigned_table_id = %s, assigned_doctor_id = %s
               WHERE queue_id = %s AND event_id = %s""",
            (new_table_id, table_info['assigned_doctor_id'], queue_id, event_id), fetch=False
        )

        return jsonify({
            'success': True,
            'message': f'Patient reassigned to table {table_info["table_number"]}'
        }), 200

    except Exception as e:
        logger.error(f"Error reassigning queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/queue/add', methods=['POST'])
@login_required
@role_required('doctor', 'admin')
def add_to_queue():
    """Add patient to a queue (Ultrasound, Doctor, Blood Test)"""
    try:
        data = request.get_json()
        event_id = get_user_event_id()

        if 'patient_id' not in data or 'queue_type' not in data:
            return jsonify({'success': False, 'error': 'patient_id and queue_type required'}), 400

        allowed_queue_types = ['Doctor', 'Ultrasound', 'Blood Test']
        if data['queue_type'] not in allowed_queue_types:
            return jsonify({'success': False, 'error': f'Invalid queue_type. Must be one of: {allowed_queue_types}'}), 400

        status = data.get('status', 'Waiting')

        # Remove patient from doctor queue first
        if data['queue_type'] in ['Ultrasound', 'Blood Test']:
            execute_query(
                "DELETE FROM patient_queue WHERE patient_id = %s AND queue_type = 'Doctor'",
                (data['patient_id'],), fetch=False
            )

        queue_number = Queue.get_next_queue_number(data['queue_type'], event_id)

        assigned_room_id = None
        if data['queue_type'] == 'Ultrasound':
            assigned_room_id = Queue.auto_assign_ultrasound_room(event_id)

        if assigned_room_id:
            result = execute_query(
                """INSERT INTO patient_queue (patient_id, queue_type, queue_number, status, assigned_room_id, event_id)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING queue_id""",
                (data['patient_id'], data['queue_type'], queue_number, status, assigned_room_id, event_id),
                fetch_one=True)
        else:
            result = execute_query(
                """INSERT INTO patient_queue (patient_id, queue_type, queue_number, status, event_id)
                   VALUES (%s, %s, %s, %s, %s) RETURNING queue_id""",
                (data['patient_id'], data['queue_type'], queue_number, status, event_id),
                fetch_one=True)

        return jsonify({
            'success': True,
            'queue_id': result['queue_id'] if result else None,
            'message': f'Patient added to {data["queue_type"]} queue'
        }), 201

    except Exception as e:
        logger.error(f"Error adding to queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/event/current', methods=['GET'])
@login_required
def get_current_event():
    """Get current event info for the logged-in user"""
    try:
        from utils.event import get_user_events, get_active_event
        event_id = get_user_event_id()

        if event_id:
            event = get_active_event(event_id)
            return jsonify({
                'success': True,
                'event': dict(event) if event else None,
                'event_id': event_id
            }), 200
        else:
            events = get_user_events()
            return jsonify({
                'success': True,
                'event': None,
                'event_id': None,
                'available_events': events,
                'needs_event_selection': len(events) > 1
            }), 200

    except Exception as e:
        logger.error(f"Error getting current event: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@doctor_bp.route('/api/event/select', methods=['POST'])
@login_required
def select_event():
    """Select which event to work on. Request: {"event_id": 1}"""
    try:
        data = request.get_json()
        event_id = data.get('event_id')

        if not event_id:
            return jsonify({'success': False, 'error': 'event_id required'}), 400

        from utils.event import set_user_event, get_active_event
        set_user_event(event_id)
        event = get_active_event(event_id)

        return jsonify({
            'success': True,
            'event': dict(event) if event else None,
            'message': f'Now working on: {event["event_name"]}' if event else 'Event selected'
        }), 200

    except Exception as e:
        logger.error(f"Error selecting event: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
