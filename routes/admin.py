"""
Admin Routes
User management, medicine management, QR code generation, and activity logs
"""

from flask import Blueprint, request, jsonify, session, render_template, send_file
from models.user import User
from models.activity_log import ActivityLog
from models.qr_code import QRCodeInventory, QRCodeGenerator
from models.database import execute_query
from utils.auth import login_required, role_required, log_activity
from utils.event import get_all_events, get_active_event, clear_event_cache
import io
import logging

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


# ===========================
# Admin Page Routes
# ===========================

@admin_bp.route('/dashboard', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def admin_dashboard():
    """Admin dashboard page"""
    return render_template('admin/dashboard.html')


@admin_bp.route('/users', methods=['GET'])
@login_required
@role_required('admin')
def users_page():
    """User management page"""
    return render_template('admin/users.html')


@admin_bp.route('/medicines', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def medicines_page():
    """Medicine management page"""
    return render_template('admin/medicines.html')


@admin_bp.route('/qr-codes', methods=['GET'])
@login_required
@role_required('admin')
def qr_codes_page():
    """QR code generator page"""
    return render_template('admin/qr_generator.html')


@admin_bp.route('/doctors', methods=['GET'])
@login_required
@role_required('admin')
def doctors_page():
    """Doctor management page"""
    return render_template('admin/doctors.html')


# ===========================
# Doctor Management API
# ===========================

@admin_bp.route('/api/doctors', methods=['GET'])
@login_required
@role_required('admin')
def get_all_doctors():
    """Get all doctors with linked user info"""
    query = """
        SELECT d.*, u.username, u.full_name as user_full_name
        FROM doctors d
        LEFT JOIN users u ON d.user_id = u.user_id
        ORDER BY d.doctor_name
    """
    doctors = execute_query(query)
    return jsonify({'success': True, 'doctors': [dict(d) for d in doctors] if doctors else []}), 200


@admin_bp.route('/api/doctors', methods=['POST'])
@login_required
@role_required('admin')
def create_doctor():
    """Create a new doctor"""
    try:
        data = request.get_json()
        if not data.get('doctor_name'):
            return jsonify({'success': False, 'error': 'doctor_name is required'}), 400

        query = """
            INSERT INTO doctors (doctor_name, specialty, phone_number, user_id)
            VALUES (%s, %s, %s, %s)
            RETURNING doctor_id
        """
        result = execute_query(query, (
            data['doctor_name'],
            data.get('specialty'),
            data.get('phone_number'),
            data.get('user_id') or None
        ), fetch_one=True)

        log_activity('doctor_created', 'doctor', result['doctor_id'],
                     f"Created doctor: {data['doctor_name']}")

        return jsonify({
            'success': True,
            'doctor_id': result['doctor_id'],
            'message': f"Doctor '{data['doctor_name']}' created"
        }), 201
    except Exception as e:
        logger.error(f"Error creating doctor: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/doctors/<int:doctor_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_doctor(doctor_id):
    """Update a doctor"""
    try:
        data = request.get_json()
        fields = []
        values = []
        for key in ['doctor_name', 'specialty', 'phone_number']:
            if key in data:
                fields.append(f"{key} = %s")
                values.append(data[key])
        if 'user_id' in data:
            fields.append("user_id = %s")
            values.append(data['user_id'] or None)
        if 'is_active' in data:
            fields.append("is_active = %s")
            values.append(data['is_active'])

        if not fields:
            return jsonify({'success': False, 'error': 'No fields to update'}), 400

        values.append(doctor_id)
        query = f"UPDATE doctors SET {', '.join(fields)} WHERE doctor_id = %s"
        execute_query(query, tuple(values), fetch=False)

        log_activity('doctor_updated', 'doctor', doctor_id, f"Updated doctor #{doctor_id}")

        return jsonify({'success': True, 'message': 'Doctor updated'}), 200
    except Exception as e:
        logger.error(f"Error updating doctor: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/doctors/<int:doctor_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_doctor(doctor_id):
    """Deactivate a doctor"""
    try:
        execute_query("UPDATE doctors SET is_active = FALSE WHERE doctor_id = %s",
                      (doctor_id,), fetch=False)
        log_activity('doctor_deactivated', 'doctor', doctor_id, f"Deactivated doctor #{doctor_id}")
        return jsonify({'success': True, 'message': 'Doctor deactivated'}), 200
    except Exception as e:
        logger.error(f"Error deactivating doctor: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ===========================
# User Management API
# ===========================

@admin_bp.route('/api/users', methods=['GET'])
@login_required
@role_required('admin')
def get_users():
    """Get all users"""
    active_only = request.args.get('active_only', 'true').lower() == 'true'
    users = User.get_all(active_only=active_only)

    # Remove password hashes from response
    for user in users:
        user.pop('password_hash', None)

    return jsonify({'success': True, 'users': users}), 200


@admin_bp.route('/api/users', methods=['POST'])
@login_required
@role_required('admin')
def create_user():
    """
    Create new user
    Request: {
        "username": "john_doctor",
        "password": "temp123",
        "full_name": "Dr. John Smith",
        "role": "doctor",
        "email": "john@example.com",
        "doctor_id": 1  // Optional: link to existing doctor
    }
    """
    data = request.get_json()

    required = ['username', 'password', 'full_name', 'role']
    for field in required:
        if field not in data:
            return jsonify({'success': False, 'error': f'Missing {field}'}), 400

    # Validate role
    valid_roles = ['admin', 'doctor', 'pharmacist', 'receptionist', 'ultrasound_tech', 'manager', 'blood_test_tech', 'org_manager']
    if data['role'] not in valid_roles:
        return jsonify({'success': False, 'error': 'Invalid role'}), 400

    try:
        # Create user
        user_id = User.create(
            username=data['username'],
            password=data['password'],
            full_name=data['full_name'],
            role=data['role'],
            email=data.get('email')
        )

        # If role is doctor and doctor_id provided, link them
        if data['role'] == 'doctor' and data.get('doctor_id'):
            execute_query(
                "UPDATE doctors SET user_id = %s WHERE doctor_id = %s",
                (user_id, data['doctor_id']),
                fetch=False
            )

        log_activity('user_created', 'user', user_id, f"Created user {data['username']}")

        return jsonify({'success': True, 'user_id': user_id}), 201

    except Exception as e:
        logger.error(f"Failed to create user: {e}")
        return jsonify({'success': False, 'error': str(e)}), 400


@admin_bp.route('/api/users/<int:user_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_user(user_id):
    """Update user"""
    data = request.get_json()

    # Don't allow updating password through this endpoint
    data.pop('password', None)
    data.pop('password_hash', None)

    try:
        User.update(user_id, **data)
        log_activity('user_updated', 'user', user_id)
        return jsonify({'success': True}), 200
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400


@admin_bp.route('/api/users/<int:user_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_user(user_id):
    """Soft delete user"""
    # Prevent deleting yourself
    if user_id == session['user_id']:
        return jsonify({'success': False, 'error': 'Cannot delete your own account'}), 400

    User.delete(user_id)
    log_activity('user_deleted', 'user', user_id)

    return jsonify({'success': True}), 200


# ===========================
# Medicine Management API
# ===========================

@admin_bp.route('/api/medicines', methods=['GET'])
@login_required
@role_required('admin', 'pharmacist', 'manager')
def get_all_medicines():
    """Get all medicines including out of stock"""
    query = "SELECT * FROM medicines ORDER BY medicine_name"
    medicines = execute_query(query)
    return jsonify({'success': True, 'medicines': [dict(m) for m in medicines] if medicines else []}), 200


@admin_bp.route('/api/medicines', methods=['POST'])
@login_required
@role_required('admin')
def create_medicine():
    """
    Create new medicine
    Request: {
        "medicine_name": "Aspirin 100mg",
        "description": "Pain relief",
        "stock_quantity": 1000,
        "unit": "tablets",
        "expiry_date": "2027-12-31"
    }
    """
    data = request.get_json()

    if 'medicine_name' not in data:
        return jsonify({'success': False, 'error': 'Medicine name required'}), 400

    query = """
        INSERT INTO medicines (medicine_name, description, stock_quantity, unit, expiry_date)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING medicine_id
    """
    result = execute_query(query, (
        data['medicine_name'],
        data.get('description'),
        data.get('stock_quantity', 0),
        data.get('unit', 'tablets'),
        data.get('expiry_date')
    ), fetch_one=True)

    medicine_id = result['medicine_id']

    # Log initial stock
    if data.get('stock_quantity', 0) > 0:
        execute_query(
            """INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by, user_id)
               VALUES (%s, %s, 'Initial stock', %s, %s)""",
            (medicine_id, data['stock_quantity'], session['full_name'], session['user_id']),
            fetch=False
        )

    log_activity('medicine_created', 'medicine', medicine_id)

    return jsonify({'success': True, 'medicine_id': medicine_id}), 201


@admin_bp.route('/api/medicines/<int:medicine_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_medicine(medicine_id):
    """Update medicine details (not stock)"""
    data = request.get_json()

    allowed_fields = ['medicine_name', 'description', 'unit', 'expiry_date']

    update_fields = []
    params = []
    for field in allowed_fields:
        if field in data:
            update_fields.append(f"{field} = %s")
            params.append(data[field])

    if not update_fields:
        return jsonify({'success': False, 'error': 'No fields to update'}), 400

    params.append(medicine_id)
    query = f"UPDATE medicines SET {', '.join(update_fields)} WHERE medicine_id = %s"
    execute_query(query, tuple(params), fetch=False)

    log_activity('medicine_updated', 'medicine', medicine_id)

    return jsonify({'success': True}), 200


@admin_bp.route('/api/medicines/<int:medicine_id>/stock', methods=['POST'])
@login_required
@role_required('admin', 'pharmacist')
def adjust_medicine_stock(medicine_id):
    """
    Adjust medicine stock
    Request: {
        "change_amount": 500,  // positive or negative
        "reason": "Restock from supplier"
    }
    """
    data = request.get_json()

    if 'change_amount' not in data:
        return jsonify({'success': False, 'error': 'change_amount required'}), 400

    change_amount = data['change_amount']
    reason = data.get('reason', 'Stock adjustment')

    # Update stock
    execute_query(
        "UPDATE medicines SET stock_quantity = stock_quantity + %s WHERE medicine_id = %s",
        (change_amount, medicine_id),
        fetch=False
    )

    # Log change
    execute_query(
        """INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by, user_id)
           VALUES (%s, %s, %s, %s, %s)""",
        (medicine_id, change_amount, reason, session['full_name'], session['user_id']),
        fetch=False
    )

    log_activity('medicine_stock_adjusted', 'medicine', medicine_id,
                 f"Adjusted stock by {change_amount}: {reason}")

    # Get updated medicine
    medicine = execute_query(
        "SELECT * FROM medicines WHERE medicine_id = %s",
        (medicine_id,),
        fetch_one=True
    )

    return jsonify({'success': True, 'medicine': dict(medicine)}), 200


# ===========================
# QR Code Management API
# ===========================

@admin_bp.route('/api/qr-codes/bulk-generate', methods=['POST'])
@login_required
@role_required('admin')
def bulk_generate_qr():
    """
    Generate bulk QR codes
    Request: {"quantity": 100}
    """
    data = request.get_json()
    quantity = data.get('quantity', 10)

    if quantity > 1000:
        return jsonify({'success': False, 'error': 'Maximum 1000 QR codes per batch'}), 400

    generated = QRCodeInventory.generate_bulk(quantity, session['user_id'])

    log_activity('qr_bulk_generated', 'qr_code', None, f"Generated {quantity} QR codes")

    return jsonify({
        'success': True,
        'quantity': len(generated),
        'qr_codes': generated
    }), 201


@admin_bp.route('/api/qr-codes/generate-pdf', methods=['POST'])
@login_required
@role_required('admin')
def generate_qr_pdf():
    """
    Generate PDF with QR codes
    Request: {"qr_codes": ["QR-123", "QR-456", ...]}
    """
    data = request.get_json()
    qr_codes = data.get('qr_codes', [])

    if not qr_codes:
        return jsonify({'success': False, 'error': 'No QR codes provided'}), 400

    pdf_bytes = QRCodeGenerator.generate_pdf_sheet(qr_codes)

    if not pdf_bytes:
        return jsonify({'success': False, 'error': 'Failed to generate PDF'}), 500

    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f'qr_codes_{len(qr_codes)}.pdf'
    )


@admin_bp.route('/api/qr-codes/inventory', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def get_qr_inventory():
    """Get QR code inventory statistics"""
    stats = QRCodeInventory.get_statistics()
    available = QRCodeInventory.get_available(limit=50)

    return jsonify({
        'success': True,
        'statistics': stats,
        'recent_available': [dict(q) for q in available] if available else []
    }), 200


@admin_bp.route('/api/qr-codes/generate-image', methods=['POST'])
@login_required
def generate_qr_image():
    """
    Generate single QR code image
    Request: {"data": "QR-123"}
    Response: {"image": "data:image/png;base64,..."}
    """
    data = request.get_json()
    qr_data = data.get('data')

    if not qr_data:
        return jsonify({'success': False, 'error': 'QR data required'}), 400

    img_base64 = QRCodeGenerator.generate_image(qr_data, size=300)

    if not img_base64:
        return jsonify({'success': False, 'error': 'Failed to generate QR image'}), 500

    return jsonify({
        'success': True,
        'image': img_base64
    }), 200


# ===========================
# Doctor Tables Management API
# ===========================

@admin_bp.route('/tables', methods=['GET'])
@login_required
@role_required('admin')
def tables_page():
    """Doctor tables management page"""
    return render_template('admin/tables.html')


@admin_bp.route('/api/tables', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def get_all_tables():
    """Get all doctor tables"""
    query = """
        SELECT t.*, d.doctor_name
        FROM doctor_tables t
        LEFT JOIN doctors d ON t.assigned_doctor_id = d.doctor_id
        ORDER BY t.table_number
    """
    tables = execute_query(query)
    return jsonify({'success': True, 'tables': [dict(t) for t in tables] if tables else []}), 200


@admin_bp.route('/api/tables', methods=['POST'])
@login_required
@role_required('admin')
def create_table():
    """
    Create new doctor table
    Request: {
        "table_number": "T6",
        "table_name": "Table 6",
        "location": "Room C",
        "assigned_doctor_id": 1
    }
    """
    data = request.get_json()

    if 'table_number' not in data:
        return jsonify({'success': False, 'error': 'Table number required'}), 400

    query = """
        INSERT INTO doctor_tables (table_number, table_name, location, assigned_doctor_id, is_active)
        VALUES (%s, %s, %s, %s, TRUE)
        RETURNING table_id
    """
    result = execute_query(query, (
        data['table_number'],
        data.get('table_name'),
        data.get('location'),
        data.get('assigned_doctor_id')
    ), fetch_one=True)

    table_id = result['table_id']
    log_activity('table_created', 'doctor_table', table_id, f"Created table {data['table_number']}")

    return jsonify({'success': True, 'table_id': table_id}), 201


@admin_bp.route('/api/tables/<int:table_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_table(table_id):
    """Update doctor table"""
    data = request.get_json()

    allowed_fields = ['table_number', 'table_name', 'location', 'assigned_doctor_id', 'is_active']

    update_fields = []
    params = []
    for field in allowed_fields:
        if field in data:
            update_fields.append(f"{field} = %s")
            params.append(data[field])

    if not update_fields:
        return jsonify({'success': False, 'error': 'No fields to update'}), 400

    params.append(table_id)
    query = f"UPDATE doctor_tables SET {', '.join(update_fields)} WHERE table_id = %s"
    execute_query(query, tuple(params), fetch=False)

    log_activity('table_updated', 'doctor_table', table_id)

    return jsonify({'success': True}), 200


@admin_bp.route('/api/tables/<int:table_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_table(table_id):
    """Soft delete table (set inactive)"""
    execute_query(
        "UPDATE doctor_tables SET is_active = FALSE WHERE table_id = %s",
        (table_id,),
        fetch=False
    )
    log_activity('table_deleted', 'doctor_table', table_id)

    return jsonify({'success': True}), 200


# ===========================
# Activity Log API
# ===========================

@admin_bp.route('/api/activity-log', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def get_activity_log():
    """Get recent activity logs"""
    limit = request.args.get('limit', 100, type=int)
    user_id = request.args.get('user_id', type=int)

    if user_id:
        logs = ActivityLog.get_by_user(user_id, limit)
    else:
        logs = ActivityLog.get_recent(limit)

    return jsonify({'success': True, 'logs': logs}), 200


# ===========================
# Event Management API
# ===========================

@admin_bp.route('/events', methods=['GET'])
@login_required
@role_required('admin')
def events_page():
    """Event management page"""
    return render_template('admin/event_setup.html')


@admin_bp.route('/api/events', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def get_events():
    """Get all events with resource counts"""
    events = get_all_events()
    return jsonify({'success': True, 'events': events}), 200


@admin_bp.route('/api/events', methods=['POST'])
@login_required
@role_required('admin')
def create_event():
    """
    Create a new event
    Request: {
        "event_name": "Charity Screening March 2026",
        "event_date": "2026-03-15",
        "location": "Community Center",
        "age_threshold": 40
    }
    """
    data = request.get_json()

    if 'event_name' not in data or 'event_date' not in data:
        return jsonify({'success': False, 'error': 'event_name and event_date required'}), 400

    query = """
        INSERT INTO event_configuration (event_name, event_date, location, age_threshold, is_active, status, org_id)
        VALUES (%s, %s, %s, %s, FALSE, 'Draft', %s)
        RETURNING config_id
    """
    result = execute_query(query, (
        data['event_name'],
        data['event_date'],
        data.get('location'),
        data.get('age_threshold', 40),
        data.get('org_id')
    ), fetch_one=True)

    event_id = result['config_id']
    log_activity('event_created', 'event', event_id, f"Created event: {data['event_name']}")
    clear_event_cache()

    return jsonify({'success': True, 'event_id': event_id}), 201


@admin_bp.route('/api/events/<int:event_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_event(event_id):
    """Update event details"""
    data = request.get_json()

    allowed_fields = ['event_name', 'event_date', 'location', 'age_threshold',
                      'num_ultrasound_rooms', 'num_doctors', 'org_id']
    update_fields = []
    params = []
    for field in allowed_fields:
        if field in data:
            update_fields.append(f"{field} = %s")
            params.append(data[field])

    if not update_fields:
        return jsonify({'success': False, 'error': 'No fields to update'}), 400

    params.append(event_id)
    query = f"UPDATE event_configuration SET {', '.join(update_fields)} WHERE config_id = %s"
    execute_query(query, tuple(params), fetch=False)

    log_activity('event_updated', 'event', event_id)
    clear_event_cache()

    return jsonify({'success': True}), 200


@admin_bp.route('/api/events/<int:event_id>/activate', methods=['POST'])
@login_required
@role_required('admin')
def activate_event(event_id):
    """Activate an event (multiple events can be active simultaneously)"""
    execute_query(
        "UPDATE event_configuration SET is_active = TRUE, status = 'Active' WHERE config_id = %s",
        (event_id,), fetch=False
    )
    log_activity('event_activated', 'event', event_id)
    clear_event_cache()

    return jsonify({'success': True, 'message': 'Event activated'}), 200


@admin_bp.route('/api/events/<int:event_id>/deactivate', methods=['POST'])
@login_required
@role_required('admin')
def deactivate_event(event_id):
    """Deactivate an event"""
    execute_query(
        "UPDATE event_configuration SET is_active = FALSE, status = 'Completed' WHERE config_id = %s",
        (event_id,), fetch=False
    )
    log_activity('event_deactivated', 'event', event_id)
    clear_event_cache()

    return jsonify({'success': True, 'message': 'Event deactivated'}), 200


# --- Event Doctors ---

@admin_bp.route('/api/events/<int:event_id>/doctors', methods=['GET'])
@login_required
@role_required('admin')
def get_event_doctors(event_id):
    """Get doctors assigned to an event"""
    query = """
        SELECT ed.*, d.doctor_name, d.specialty, d.phone_number
        FROM event_doctors ed
        JOIN doctors d ON ed.doctor_id = d.doctor_id
        WHERE ed.event_id = %s AND ed.is_active = TRUE
        ORDER BY d.doctor_name
    """
    doctors = execute_query(query, (event_id,))
    return jsonify({'success': True, 'doctors': [dict(d) for d in doctors] if doctors else []}), 200


@admin_bp.route('/api/events/<int:event_id>/doctors', methods=['POST'])
@login_required
@role_required('admin')
def assign_event_doctors(event_id):
    """
    Assign doctors to an event
    Request: {"doctor_ids": [1, 2, 3]}
    """
    data = request.get_json()
    doctor_ids = data.get('doctor_ids', [])

    # Deactivate all doctors for this event first
    execute_query(
        "UPDATE event_doctors SET is_active = FALSE WHERE event_id = %s",
        (event_id,), fetch=False
    )

    # Then activate/insert only the selected ones
    for doctor_id in doctor_ids:
        execute_query(
            """INSERT INTO event_doctors (event_id, doctor_id, is_active)
               VALUES (%s, %s, TRUE)
               ON CONFLICT (event_id, doctor_id) DO UPDATE SET is_active = TRUE""",
            (event_id, doctor_id), fetch=False
        )

    log_activity('event_doctors_assigned', 'event', event_id, f"Assigned {len(doctor_ids)} doctors")
    return jsonify({'success': True, 'count': len(doctor_ids)}), 200


@admin_bp.route('/api/events/<int:event_id>/doctors/<int:doctor_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def remove_event_doctor(event_id, doctor_id):
    """Remove a doctor from an event"""
    execute_query(
        "UPDATE event_doctors SET is_active = FALSE WHERE event_id = %s AND doctor_id = %s",
        (event_id, doctor_id), fetch=False
    )
    return jsonify({'success': True}), 200


# --- Event Medicines (Cabinet) ---

@admin_bp.route('/api/events/<int:event_id>/medicines', methods=['GET'])
@login_required
@role_required('admin', 'manager')
def get_event_medicines(event_id):
    """Get medicines in an event's cabinet"""
    query = """
        SELECT em.*, m.medicine_name, m.description, m.unit, m.expiry_date
        FROM event_medicines em
        JOIN medicines m ON em.medicine_id = m.medicine_id
        WHERE em.event_id = %s
        ORDER BY m.medicine_name
    """
    medicines = execute_query(query, (event_id,))
    return jsonify({'success': True, 'medicines': [dict(m) for m in medicines] if medicines else []}), 200


@admin_bp.route('/api/events/<int:event_id>/medicines', methods=['POST'])
@login_required
@role_required('admin')
def add_event_medicines(event_id):
    """
    Add medicines to an event's cabinet with stock
    Request: {"medicines": [{"medicine_id": 1, "stock_quantity": 500}, ...]}
    """
    data = request.get_json()
    medicines = data.get('medicines', [])

    count = 0
    for med in medicines:
        execute_query(
            """INSERT INTO event_medicines (event_id, medicine_id, stock_quantity, is_active)
               VALUES (%s, %s, %s, TRUE)
               ON CONFLICT (event_id, medicine_id)
               DO UPDATE SET stock_quantity = event_medicines.stock_quantity + EXCLUDED.stock_quantity,
                            is_active = TRUE""",
            (event_id, med['medicine_id'], med.get('stock_quantity', 0)), fetch=False
        )
        count += 1

    log_activity('event_medicines_added', 'event', event_id, f"Added {count} medicines to cabinet")
    return jsonify({'success': True, 'count': count}), 200


@admin_bp.route('/api/events/<int:event_id>/medicines/<int:medicine_id>/stock', methods=['PUT'])
@login_required
@role_required('admin')
def update_event_medicine_stock(event_id, medicine_id):
    """
    Update stock for a specific medicine in an event's cabinet
    Request: {"stock_quantity": 1000} or {"change_amount": 500}
    """
    data = request.get_json()

    if 'stock_quantity' in data:
        execute_query(
            "UPDATE event_medicines SET stock_quantity = %s WHERE event_id = %s AND medicine_id = %s",
            (data['stock_quantity'], event_id, medicine_id), fetch=False
        )
    elif 'change_amount' in data:
        execute_query(
            "UPDATE event_medicines SET stock_quantity = stock_quantity + %s WHERE event_id = %s AND medicine_id = %s",
            (data['change_amount'], event_id, medicine_id), fetch=False
        )
    else:
        return jsonify({'success': False, 'error': 'stock_quantity or change_amount required'}), 400

    # Log
    execute_query(
        """INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by, event_id)
           VALUES (%s, %s, %s, %s, %s)""",
        (medicine_id, data.get('change_amount', data.get('stock_quantity', 0)),
         'Event stock adjustment', session.get('full_name', 'Admin'), event_id),
        fetch=False
    )

    return jsonify({'success': True}), 200


# --- Event Ultrasound Rooms ---

@admin_bp.route('/api/events/<int:event_id>/rooms', methods=['GET'])
@login_required
@role_required('admin')
def get_event_rooms(event_id):
    """Get ultrasound rooms assigned to an event"""
    query = """
        SELECT er.*, r.room_number, r.location,
               d.doctor_name, u.full_name as staff_name
        FROM event_ultrasound_rooms er
        JOIN ultrasound_rooms r ON er.room_id = r.room_id
        LEFT JOIN doctors d ON er.assigned_doctor_id = d.doctor_id
        LEFT JOIN users u ON er.assigned_staff_id = u.user_id
        WHERE er.event_id = %s AND er.is_active = TRUE
        ORDER BY r.room_number
    """
    rooms = execute_query(query, (event_id,))
    return jsonify({'success': True, 'rooms': [dict(r) for r in rooms] if rooms else []}), 200


@admin_bp.route('/api/events/<int:event_id>/rooms', methods=['POST'])
@login_required
@role_required('admin')
def create_event_room(event_id):
    """
    Create an ultrasound room for this event.
    Request: {"room_number": "US-1", "location": "Room A", "assigned_doctor_id": 3, "assigned_staff_id": 5}
    """
    try:
        data = request.get_json()
        if not data.get('room_number'):
            return jsonify({'success': False, 'error': 'room_number is required'}), 400

        # Create in master table
        result = execute_query(
            "INSERT INTO ultrasound_rooms (room_number, location) VALUES (%s, %s) RETURNING room_id",
            (data['room_number'], data.get('location')), fetch_one=True
        )
        room_id = result['room_id']

        # Link to event with doctor and staff assignment
        execute_query(
            """INSERT INTO event_ultrasound_rooms (event_id, room_id, assigned_doctor_id, assigned_staff_id, is_active)
               VALUES (%s, %s, %s, %s, TRUE)
               ON CONFLICT (event_id, room_id)
               DO UPDATE SET assigned_doctor_id = EXCLUDED.assigned_doctor_id,
                            assigned_staff_id = EXCLUDED.assigned_staff_id, is_active = TRUE""",
            (event_id, room_id, data.get('assigned_doctor_id'), data.get('assigned_staff_id')), fetch=False
        )

        log_activity('event_room_created', 'event', event_id, f"Created room {data['room_number']}")
        return jsonify({'success': True, 'room_id': room_id, 'message': 'Room created'}), 201
    except Exception as e:
        logger.error(f"Error creating event room: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/events/<int:event_id>/rooms/<int:room_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_event_room(event_id, room_id):
    """Update a room's details and/or doctor/staff assignment"""
    try:
        data = request.get_json()

        # Update master table fields (room_number, location)
        fields, values = [], []
        for key in ['room_number', 'location']:
            if key in data:
                fields.append(f"{key} = %s")
                values.append(data[key])
        if fields:
            values.append(room_id)
            execute_query(f"UPDATE ultrasound_rooms SET {', '.join(fields)} WHERE room_id = %s",
                          tuple(values), fetch=False)

        # Update doctor/staff assignment on junction table
        junction_fields, junction_values = [], []
        for key in ['assigned_doctor_id', 'assigned_staff_id']:
            if key in data:
                junction_fields.append(f"{key} = %s")
                junction_values.append(data.get(key) or None)
        if junction_fields:
            junction_values.extend([event_id, room_id])
            execute_query(
                f"UPDATE event_ultrasound_rooms SET {', '.join(junction_fields)} WHERE event_id = %s AND room_id = %s",
                tuple(junction_values), fetch=False
            )

        return jsonify({'success': True, 'message': 'Room updated'}), 200
    except Exception as e:
        logger.error(f"Error updating event room: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/events/<int:event_id>/rooms/<int:room_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_event_room(event_id, room_id):
    """Remove a room from the event, reassigning waiting patients to another room"""
    try:
        # Check for waiting/in-progress patients in this room
        waiting = execute_query(
            """SELECT COUNT(*) as cnt FROM patient_queue
               WHERE assigned_room_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
            (room_id, event_id), fetch_one=True
        )
        waiting_count = waiting['cnt'] if waiting else 0

        reassigned_to = None
        if waiting_count > 0:
            # Find another active room in this event
            alt_room = execute_query(
                """SELECT er.room_id
                   FROM event_ultrasound_rooms er
                   WHERE er.event_id = %s AND er.room_id != %s AND er.is_active = TRUE
                   ORDER BY (SELECT COUNT(*) FROM patient_queue pq
                             WHERE pq.assigned_room_id = er.room_id AND pq.status = 'Waiting' AND pq.event_id = %s) ASC
                   LIMIT 1""",
                (event_id, room_id, event_id), fetch_one=True
            )

            if alt_room:
                execute_query(
                    """UPDATE patient_queue
                       SET assigned_room_id = %s
                       WHERE assigned_room_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
                    (alt_room['room_id'], room_id, event_id), fetch=False
                )
                reassigned_to = alt_room['room_id']
            else:
                execute_query(
                    """UPDATE patient_queue
                       SET assigned_room_id = NULL
                       WHERE assigned_room_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
                    (room_id, event_id), fetch=False
                )

        execute_query(
            "UPDATE event_ultrasound_rooms SET is_active = FALSE WHERE event_id = %s AND room_id = %s",
            (event_id, room_id), fetch=False
        )
        execute_query("UPDATE ultrasound_rooms SET is_active = FALSE WHERE room_id = %s",
                      (room_id,), fetch=False)

        msg = 'Room removed'
        if waiting_count > 0:
            if reassigned_to:
                msg = f'Room removed. {waiting_count} patient(s) reassigned to another room.'
            else:
                msg = f'Room removed. {waiting_count} patient(s) unassigned (no other rooms available).'

        return jsonify({'success': True, 'message': msg, 'reassigned_count': waiting_count}), 200
    except Exception as e:
        logger.error(f"Error deleting event room: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# --- Event Doctor Tables ---

@admin_bp.route('/api/events/<int:event_id>/tables', methods=['GET'])
@login_required
@role_required('admin')
def get_event_tables(event_id):
    """Get doctor tables for this event"""
    query = """
        SELECT et.*, t.table_number, t.table_name, t.location, d.doctor_name
        FROM event_doctor_tables et
        JOIN doctor_tables t ON et.table_id = t.table_id
        LEFT JOIN doctors d ON et.assigned_doctor_id = d.doctor_id
        WHERE et.event_id = %s AND et.is_active = TRUE
        ORDER BY t.table_number
    """
    tables = execute_query(query, (event_id,))
    return jsonify({'success': True, 'tables': [dict(t) for t in tables] if tables else []}), 200


@admin_bp.route('/api/events/<int:event_id>/tables', methods=['POST'])
@login_required
@role_required('admin')
def create_event_table(event_id):
    """
    Create a doctor table for this event.
    Request: {"table_number": "T1", "table_name": "Table 1", "location": "Main Hall", "assigned_doctor_id": 3}
    """
    try:
        data = request.get_json()
        if not data.get('table_number'):
            return jsonify({'success': False, 'error': 'table_number is required'}), 400

        # Create in master table
        result = execute_query(
            """INSERT INTO doctor_tables (table_number, table_name, location)
               VALUES (%s, %s, %s) RETURNING table_id""",
            (data['table_number'], data.get('table_name'), data.get('location')),
            fetch_one=True
        )
        table_id = result['table_id']

        # Link to event with doctor assignment
        execute_query(
            """INSERT INTO event_doctor_tables (event_id, table_id, assigned_doctor_id, is_active)
               VALUES (%s, %s, %s, TRUE)
               ON CONFLICT (event_id, table_id)
               DO UPDATE SET assigned_doctor_id = EXCLUDED.assigned_doctor_id, is_active = TRUE""",
            (event_id, table_id, data.get('assigned_doctor_id')), fetch=False
        )

        log_activity('event_table_created', 'event', event_id, f"Created table {data['table_number']}")
        return jsonify({'success': True, 'table_id': table_id, 'message': 'Table created'}), 201
    except Exception as e:
        logger.error(f"Error creating event table: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/events/<int:event_id>/tables/<int:table_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_event_table(event_id, table_id):
    """Update a table's details and/or doctor assignment"""
    try:
        data = request.get_json()

        # Update master table fields
        fields, values = [], []
        for key in ['table_number', 'table_name', 'location']:
            if key in data:
                fields.append(f"{key} = %s")
                values.append(data[key])
        if fields:
            values.append(table_id)
            execute_query(f"UPDATE doctor_tables SET {', '.join(fields)} WHERE table_id = %s",
                          tuple(values), fetch=False)

        # Update doctor assignment on junction table
        if 'assigned_doctor_id' in data:
            execute_query(
                "UPDATE event_doctor_tables SET assigned_doctor_id = %s WHERE event_id = %s AND table_id = %s",
                (data.get('assigned_doctor_id') or None, event_id, table_id), fetch=False
            )

        return jsonify({'success': True, 'message': 'Table updated'}), 200
    except Exception as e:
        logger.error(f"Error updating event table: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@admin_bp.route('/api/events/<int:event_id>/tables/<int:table_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_event_table(event_id, table_id):
    """Remove a table from the event, reassigning waiting patients to another table"""
    try:
        # Check for waiting/in-progress patients at this table
        waiting = execute_query(
            """SELECT COUNT(*) as cnt FROM patient_queue
               WHERE assigned_table_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
            (table_id, event_id), fetch_one=True
        )
        waiting_count = waiting['cnt'] if waiting else 0

        reassigned_to = None
        if waiting_count > 0:
            # Find another active table in this event to reassign patients
            alt_table = execute_query(
                """SELECT et.table_id, et.assigned_doctor_id
                   FROM event_doctor_tables et
                   WHERE et.event_id = %s AND et.table_id != %s AND et.is_active = TRUE
                   ORDER BY (SELECT COUNT(*) FROM patient_queue pq
                             WHERE pq.assigned_table_id = et.table_id AND pq.status = 'Waiting' AND pq.event_id = %s) ASC
                   LIMIT 1""",
                (event_id, table_id, event_id), fetch_one=True
            )

            if alt_table:
                # Reassign patients to the least-loaded alternative table
                execute_query(
                    """UPDATE patient_queue
                       SET assigned_table_id = %s, assigned_doctor_id = %s
                       WHERE assigned_table_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
                    (alt_table['table_id'], alt_table['assigned_doctor_id'], table_id, event_id), fetch=False
                )
                reassigned_to = alt_table['table_id']
            else:
                # No other table available — clear table assignment so patients remain visible
                execute_query(
                    """UPDATE patient_queue
                       SET assigned_table_id = NULL
                       WHERE assigned_table_id = %s AND event_id = %s AND status IN ('Waiting', 'In Progress')""",
                    (table_id, event_id), fetch=False
                )

        execute_query(
            "UPDATE event_doctor_tables SET is_active = FALSE WHERE event_id = %s AND table_id = %s",
            (event_id, table_id), fetch=False
        )
        execute_query("UPDATE doctor_tables SET is_active = FALSE WHERE table_id = %s",
                      (table_id,), fetch=False)

        msg = 'Table removed'
        if waiting_count > 0:
            if reassigned_to:
                msg = f'Table removed. {waiting_count} patient(s) reassigned to another table.'
            else:
                msg = f'Table removed. {waiting_count} patient(s) unassigned (no other tables available).'

        return jsonify({'success': True, 'message': msg, 'reassigned_count': waiting_count}), 200
    except Exception as e:
        logger.error(f"Error deleting event table: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# --- Event Users (Staff) ---

@admin_bp.route('/api/events/<int:event_id>/staff', methods=['GET'])
@login_required
@role_required('admin')
def get_event_staff(event_id):
    """Get staff assigned to an event"""
    query = """
        SELECT eu.*, u.username, u.full_name, u.role, u.email
        FROM event_users eu
        JOIN users u ON eu.user_id = u.user_id
        WHERE eu.event_id = %s AND eu.is_active = TRUE
        ORDER BY u.full_name
    """
    staff = execute_query(query, (event_id,))
    return jsonify({'success': True, 'staff': [dict(s) for s in staff] if staff else []}), 200


@admin_bp.route('/api/events/<int:event_id>/staff', methods=['POST'])
@login_required
@role_required('admin')
def assign_event_staff(event_id):
    """
    Assign staff to an event
    Request: {"user_ids": [1, 2, 3]}
    """
    data = request.get_json()
    user_ids = data.get('user_ids', [])

    # Deactivate all staff first, then activate selected
    execute_query(
        "UPDATE event_users SET is_active = FALSE WHERE event_id = %s",
        (event_id,), fetch=False
    )

    for user_id in user_ids:
        # Get user's default role
        user = execute_query("SELECT role FROM users WHERE user_id = %s", (user_id,), fetch_one=True)
        role = user['role'] if user else None

        execute_query(
            """INSERT INTO event_users (event_id, user_id, role_at_event, is_active)
               VALUES (%s, %s, %s, TRUE)
               ON CONFLICT (event_id, user_id) DO UPDATE SET is_active = TRUE""",
            (event_id, user_id, role), fetch=False
        )

    log_activity('event_staff_assigned', 'event', event_id, f"Assigned {len(user_ids)} staff")
    return jsonify({'success': True, 'count': len(user_ids)}), 200


# --- Master resource lists (for picking from) ---

@admin_bp.route('/api/master/doctors', methods=['GET'])
@login_required
@role_required('admin')
def get_master_doctors():
    """Get all doctors (master list for event assignment)"""
    doctors = execute_query("SELECT * FROM doctors ORDER BY doctor_name")
    return jsonify({'success': True, 'doctors': [dict(d) for d in doctors] if doctors else []}), 200


@admin_bp.route('/api/master/medicines', methods=['GET'])
@login_required
@role_required('admin')
def get_master_medicines():
    """Get all medicines (master catalog for event cabinet setup)"""
    medicines = execute_query("SELECT * FROM medicines ORDER BY medicine_name")
    return jsonify({'success': True, 'medicines': [dict(m) for m in medicines] if medicines else []}), 200


@admin_bp.route('/api/master/rooms', methods=['GET'])
@login_required
@role_required('admin')
def get_master_rooms():
    """Get all ultrasound rooms (master list)"""
    rooms = execute_query("SELECT * FROM ultrasound_rooms ORDER BY room_number")
    return jsonify({'success': True, 'rooms': [dict(r) for r in rooms] if rooms else []}), 200


@admin_bp.route('/api/master/tables', methods=['GET'])
@login_required
@role_required('admin')
def get_master_tables():
    """Get all doctor tables (master list)"""
    query = """
        SELECT t.*, d.doctor_name
        FROM doctor_tables t
        LEFT JOIN doctors d ON t.assigned_doctor_id = d.doctor_id
        ORDER BY t.table_number
    """
    tables = execute_query(query)
    return jsonify({'success': True, 'tables': [dict(t) for t in tables] if tables else []}), 200
