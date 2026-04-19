"""
Pharmacy interface API routes

Updated to support SOFT RESERVATION system:
- Pharmacists see full stock details (total, reserved, available)
- Dispensing converts reservations to actual deductions
- Can override/cancel reservations if needed
"""
from flask import Blueprint, request, jsonify, session
from models.prescription import PharmacyQueue, Prescription
from models.medicine import Medicine
from models.database import execute_query, get_db_connection, close_db_connection
from utils.auth import login_required, role_required
from utils.event import get_user_event_id
import logging

logger = logging.getLogger(__name__)

pharmacy_bp = Blueprint('pharmacy', __name__)


@pharmacy_bp.route('/api/pharmacy-queue', methods=['GET'])
@login_required
@role_required('pharmacist', 'admin')
def get_pharmacy_queue():
    """
    Get pharmacy print queue

    Query params:
        status: Optional filter by status ('Pending' or 'Printed')
    """
    try:
        status = request.args.get('status')

        if status and status not in ['Pending', 'Printed']:
            return jsonify({'success': False, 'error': 'Invalid status. Must be Pending or Printed'}), 400

        event_id = get_user_event_id()
        queue = PharmacyQueue.get_queue(status, event_id=event_id)

        return jsonify({
            'success': True,
            'queue': [dict(q) for q in queue] if queue else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting pharmacy queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/dispense/<int:prescription_id>', methods=['POST'])
@login_required
@role_required('pharmacist', 'admin')
def dispense_prescription(prescription_id):
    """
    Dispense prescription - converts reservations to actual stock deductions

    Request JSON:
    {
        "dispensed_by": "Pharmacist Name",
        "notes": "Optional notes"
    }

    This will:
    1. Convert all reserved items to actual stock deductions
    2. Mark pharmacy queue as printed/dispensed
    3. Update patient status to completed
    """
    try:
        data = request.get_json() or {}

        dispensed_by = data.get('dispensed_by') or session.get('full_name', 'Pharmacist')
        notes = data.get('notes')

        # Check if reservation system is active
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        # Verify the prescription exists and belongs to the pharmacist's event
        presc_event = execute_query(
            "SELECT event_id, patient_id FROM prescriptions WHERE prescription_id = %s",
            (prescription_id,), fetch_one=True
        )
        if not presc_event:
            return jsonify({'success': False, 'error': 'Prescription not found'}), 404

        user_event_id = get_user_event_id()
        presc_event_id = presc_event.get('event_id')

        # Authorization: pharmacist may only dispense for their own event.
        # Allow if either side lacks an event_id (legacy / admin mode).
        if user_event_id and presc_event_id and user_event_id != presc_event_id:
            logger.warning(
                f"Unauthorized dispense attempt by user '{session.get('username')}': "
                f"user event={user_event_id}, prescription event={presc_event_id}, "
                f"prescription_id={prescription_id}"
            )
            return jsonify({
                'success': False,
                'error': 'Unauthorized: this prescription belongs to a different event'
            }), 403

        # Find the pharmacy queue entry
        queue_query = """
            SELECT queue_id FROM pharmacy_print_queue
            WHERE prescription_id = %s
            AND status = 'Pending'
            LIMIT 1
        """
        queue_result = execute_query(queue_query, (prescription_id,), fetch_one=True)

        if not queue_result:
            return jsonify({'success': False, 'error': 'Prescription not found in pending queue'}), 404

        # Use the prescription's event_id for stock scoping (authoritative)
        event_id = presc_event_id or user_event_id

        # Check if this event uses an org's cabinet
        org_id = None
        if event_id:
            from utils.event import get_event_org_id
            org_id = get_event_org_id(event_id)

        if has_reservation_system:
            # NEW SYSTEM: Convert reservations to deductions
            conn = get_db_connection()
            conn.autocommit = False
            cursor = conn.cursor()

            try:
                # Get all reserved items for this prescription
                cursor.execute("""
                    SELECT pi.item_id, pi.medicine_id, pi.quantity, pi.reservation_status,
                           m.medicine_name, m.stock_quantity
                    FROM prescription_items pi
                    JOIN medicines m ON pi.medicine_id = m.medicine_id
                    WHERE pi.prescription_id = %s
                """, (prescription_id,))

                items = cursor.fetchall()
                dispensed_items = []
                warnings = []

                for item in items:
                    if item['reservation_status'] == 'Reserved':
                        # Lock and get stock from appropriate table
                        # Priority: org_medicines > event_medicines > global medicines
                        if org_id:
                            cursor.execute("""
                                SELECT stock_quantity, reserved_quantity
                                FROM org_medicines
                                WHERE medicine_id = %s AND org_id = %s
                                FOR UPDATE
                            """, (item['medicine_id'], org_id))
                        elif event_id:
                            cursor.execute("""
                                SELECT stock_quantity, reserved_quantity
                                FROM event_medicines
                                WHERE medicine_id = %s AND event_id = %s
                                FOR UPDATE
                            """, (item['medicine_id'], event_id))
                        else:
                            cursor.execute("""
                                SELECT stock_quantity, reserved_quantity
                                FROM medicines
                                WHERE medicine_id = %s
                                FOR UPDATE
                            """, (item['medicine_id'],))

                        stock_info = cursor.fetchone()

                        # Deduct from actual stock and release reservation
                        if org_id:
                            cursor.execute("""
                                UPDATE org_medicines
                                SET stock_quantity = stock_quantity - %s,
                                    reserved_quantity = reserved_quantity - %s,
                                    updated_at = CURRENT_TIMESTAMP
                                WHERE medicine_id = %s AND org_id = %s
                            """, (item['quantity'], item['quantity'], item['medicine_id'], org_id))
                        elif event_id:
                            cursor.execute("""
                                UPDATE event_medicines
                                SET stock_quantity = stock_quantity - %s,
                                    reserved_quantity = reserved_quantity - %s,
                                    updated_at = CURRENT_TIMESTAMP
                                WHERE medicine_id = %s AND event_id = %s
                            """, (item['quantity'], item['quantity'], item['medicine_id'], event_id))
                        else:
                            cursor.execute("""
                                UPDATE medicines
                                SET stock_quantity = stock_quantity - %s,
                                    reserved_quantity = reserved_quantity - %s,
                                    version = version + 1,
                                    updated_at = CURRENT_TIMESTAMP
                                WHERE medicine_id = %s
                            """, (item['quantity'], item['quantity'], item['medicine_id']))

                        # Update prescription item status
                        cursor.execute("""
                            UPDATE prescription_items
                            SET reservation_status = 'Dispensed',
                                dispensed_at = CURRENT_TIMESTAMP,
                                dispensed_by = %s
                            WHERE item_id = %s
                        """, (dispensed_by, item['item_id']))

                        # Log the dispensing
                        cursor.execute("""
                            INSERT INTO medicine_stock_log
                            (medicine_id, change_amount, reason, prescription_id, performed_by,
                             previous_quantity, new_quantity, event_id)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """, (
                            item['medicine_id'],
                            -item['quantity'],
                            f"Dispensed for prescription #{prescription_id}",
                            prescription_id,
                            dispensed_by,
                            stock_info['stock_quantity'],
                            stock_info['stock_quantity'] - item['quantity'],
                            event_id
                        ))

                        dispensed_items.append({
                            'medicine_name': item['medicine_name'],
                            'quantity': item['quantity']
                        })

                    elif item['reservation_status'] == 'Dispensed':
                        warnings.append(f"{item['medicine_name']} already dispensed")

                    elif item['reservation_status'] in ('Cancelled', 'Expired'):
                        warnings.append(f"{item['medicine_name']} reservation was {item['reservation_status'].lower()}")

                # Mark pharmacy queue as printed/dispensed
                cursor.execute("""
                    UPDATE pharmacy_print_queue
                    SET status = 'Printed',
                        printed_by = %s,
                        printed_at = CURRENT_TIMESTAMP,
                        notes = %s
                    WHERE queue_id = %s
                """, (dispensed_by, notes, queue_result['queue_id']))

                # Get patient_id and update status
                cursor.execute("""
                    SELECT patient_id FROM prescriptions WHERE prescription_id = %s
                """, (prescription_id,))
                patient_result = cursor.fetchone()

                if patient_result:
                    cursor.execute("""
                        UPDATE patients
                        SET current_status = 'Completed',
                            updated_at = CURRENT_TIMESTAMP
                        WHERE patient_id = %s
                    """, (patient_result['patient_id'],))

                conn.commit()
                cursor.close()
                close_db_connection(conn)

                return jsonify({
                    'success': True,
                    'message': 'Prescription dispensed successfully',
                    'dispensed_items': dispensed_items,
                    'warnings': warnings if warnings else None
                }), 200

            except Exception as e:
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                raise e

        else:
            # OLD SYSTEM: Just mark as printed (stock already deducted)
            PharmacyQueue.mark_as_printed(queue_result['queue_id'], dispensed_by, notes)

            return jsonify({
                'success': True,
                'message': 'Prescription dispensed successfully'
            }), 200

    except Exception as e:
        logger.error(f"Error dispensing prescription: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/medicine/<int:medicine_id>/stock', methods=['PUT'])
@login_required
@role_required('pharmacist', 'admin')
def update_medicine_stock(medicine_id):
    """
    Update medicine stock

    Request JSON:
    {
        "quantity": 100,
        "action": "add" | "set",
        "reason": "Restock",
        "performed_by": "Pharmacist Name"
    }
    """
    try:
        data = request.get_json()

        # Validate required fields
        if 'quantity' not in data or 'action' not in data:
            return jsonify({'success': False, 'error': 'Quantity and action required'}), 400

        quantity = data['quantity']
        action = data['action']
        reason = data.get('reason', 'Manual stock adjustment')
        performed_by = data.get('performed_by', 'Pharmacist')

        if action == 'add':
            Medicine.add_stock(medicine_id, quantity, reason, performed_by)
        elif action == 'set':
            Medicine.update_stock(medicine_id, quantity)
            # Log the change
            from models.database import execute_query
            execute_query(
                """
                INSERT INTO medicine_stock_log (medicine_id, change_amount, reason, performed_by)
                VALUES (%s, %s, %s, %s)
                """,
                (medicine_id, quantity, reason, performed_by),
                fetch=False
            )
        else:
            return jsonify({'success': False, 'error': 'Invalid action. Must be add or set'}), 400

        # Get updated medicine info
        medicine = Medicine.get_by_id(medicine_id)

        return jsonify({
            'success': True,
            'message': 'Stock updated successfully',
            'medicine': dict(medicine) if medicine else None
        }), 200

    except Exception as e:
        logger.error(f"Error updating medicine stock: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/medicines/low-stock', methods=['GET'])
@login_required
@role_required('pharmacist', 'admin')
def get_low_stock_medicines():
    """
    Get medicines with low stock

    Query params:
        threshold: Stock threshold (default 100)
    """
    try:
        threshold = request.args.get('threshold', 100, type=int)
        medicines = Medicine.get_low_stock(threshold)

        return jsonify({
            'success': True,
            'medicines': [dict(m) for m in medicines] if medicines else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting low stock medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/medicine/<int:medicine_id>/log', methods=['GET'])
@login_required
@role_required('pharmacist', 'admin')
def get_medicine_stock_log(medicine_id):
    """Get stock change log for a medicine"""
    try:
        limit = request.args.get('limit', 50, type=int)
        log = Medicine.get_stock_log(medicine_id, limit)

        return jsonify({
            'success': True,
            'log': [dict(l) for l in log] if log else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting stock log: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# RESERVATION MANAGEMENT ENDPOINTS
# ============================================================================

@pharmacy_bp.route('/api/pharmacy/reservations', methods=['GET'])
@login_required
@role_required('pharmacist', 'admin')
def get_pending_reservations():
    """
    Get all pending medicine reservations

    Query params:
        prescription_id: Optional filter by prescription
    """
    try:
        prescription_id = request.args.get('prescription_id', type=int)

        # Check if reservation system is active
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        if not has_reservation_system:
            return jsonify({
                'success': True,
                'reservations': [],
                'message': 'Reservation system not active'
            }), 200

        if prescription_id:
            query = """
                SELECT pi.item_id, pi.prescription_id, pi.medicine_id, pi.quantity,
                       pi.reserved_at, pi.reservation_status,
                       m.medicine_name, m.stock_quantity, m.reserved_quantity,
                       p.patient_id,
                       pat.first_name || ' ' || pat.last_name as patient_name,
                       d.doctor_name,
                       EXTRACT(EPOCH FROM (NOW() - pi.reserved_at))/3600 as hours_pending
                FROM prescription_items pi
                JOIN medicines m ON pi.medicine_id = m.medicine_id
                JOIN prescriptions p ON pi.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                LEFT JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE pi.prescription_id = %s
                ORDER BY pi.reserved_at ASC
            """
            reservations = execute_query(query, (prescription_id,))
        else:
            query = """
                SELECT pi.item_id, pi.prescription_id, pi.medicine_id, pi.quantity,
                       pi.reserved_at, pi.reservation_status,
                       m.medicine_name, m.stock_quantity, m.reserved_quantity,
                       p.patient_id,
                       pat.first_name || ' ' || pat.last_name as patient_name,
                       d.doctor_name,
                       EXTRACT(EPOCH FROM (NOW() - pi.reserved_at))/3600 as hours_pending
                FROM prescription_items pi
                JOIN medicines m ON pi.medicine_id = m.medicine_id
                JOIN prescriptions p ON pi.prescription_id = p.prescription_id
                JOIN patients pat ON p.patient_id = pat.patient_id
                LEFT JOIN doctors d ON p.doctor_id = d.doctor_id
                WHERE pi.reservation_status = 'Reserved'
                ORDER BY pi.reserved_at ASC
                LIMIT 100
            """
            reservations = execute_query(query)

        return jsonify({
            'success': True,
            'reservations': [dict(r) for r in reservations] if reservations else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting reservations: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/reservation/<int:item_id>/cancel', methods=['POST'])
@login_required
@role_required('pharmacist', 'admin')
def cancel_reservation(item_id):
    """
    Cancel a medicine reservation and release stock

    Request JSON:
    {
        "reason": "Patient did not pick up"
    }
    """
    try:
        data = request.get_json() or {}
        reason = data.get('reason', 'Cancelled by pharmacist')
        cancelled_by = session.get('full_name', 'Pharmacist')

        # Check if reservation system is active
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        if not has_reservation_system:
            return jsonify({
                'success': False,
                'error': 'Reservation system not active'
            }), 400

        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()

        try:
            # Get reservation details
            cursor.execute("""
                SELECT medicine_id, quantity, reservation_status, prescription_id
                FROM prescription_items
                WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))

            item = cursor.fetchone()

            if not item:
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                return jsonify({'success': False, 'error': 'Reservation not found'}), 404

            if item['reservation_status'] != 'Reserved':
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                return jsonify({
                    'success': False,
                    'error': f"Cannot cancel: status is {item['reservation_status']}"
                }), 400

            # Release the reservation
            cursor.execute("""
                UPDATE medicines
                SET reserved_quantity = reserved_quantity - %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE medicine_id = %s
            """, (item['quantity'], item['medicine_id']))

            # Update prescription item status
            cursor.execute("""
                UPDATE prescription_items
                SET reservation_status = 'Cancelled',
                    notes = COALESCE(notes || '; ', '') || %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE item_id = %s
            """, (f"{reason} by {cancelled_by}", item_id))

            # Log the cancellation
            cursor.execute("""
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, prescription_id, performed_by)
                VALUES (%s, 0, %s, %s, %s)
            """, (
                item['medicine_id'],
                f"Reservation cancelled: {reason}",
                item['prescription_id'],
                cancelled_by
            ))

            conn.commit()
            cursor.close()
            close_db_connection(conn)

            return jsonify({
                'success': True,
                'message': 'Reservation cancelled successfully',
                'released_quantity': item['quantity']
            }), 200

        except Exception as e:
            conn.rollback()
            cursor.close()
            close_db_connection(conn)
            raise e

    except Exception as e:
        logger.error(f"Error cancelling reservation: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/dispense-direct', methods=['POST'])
@login_required
@role_required('pharmacist', 'admin')
def dispense_direct():
    """
    Direct dispense without prior reservation (pharmacist override)

    Use when:
    - Reservation expired but patient arrived
    - Need to dispense different quantity
    - Emergency dispense

    Request JSON:
    {
        "medicine_id": 1,
        "quantity": 10,
        "prescription_id": 123,  // Optional
        "reason": "Emergency dispense"
    }
    """
    try:
        data = request.get_json()

        if 'medicine_id' not in data or 'quantity' not in data:
            return jsonify({'success': False, 'error': 'medicine_id and quantity required'}), 400

        medicine_id = data['medicine_id']
        quantity = data['quantity']
        prescription_id = data.get('prescription_id')
        reason = data.get('reason', 'Direct dispense by pharmacist')
        dispensed_by = session.get('full_name', 'Pharmacist')

        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()

        try:
            # Lock the medicine row
            cursor.execute("""
                SELECT stock_quantity, reserved_quantity, version, medicine_name
                FROM medicines
                WHERE medicine_id = %s
                FOR UPDATE
            """, (medicine_id,))

            medicine = cursor.fetchone()

            if not medicine:
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                return jsonify({'success': False, 'error': 'Medicine not found'}), 404

            if medicine['stock_quantity'] < quantity:
                conn.rollback()
                cursor.close()
                close_db_connection(conn)
                return jsonify({
                    'success': False,
                    'error': f"Insufficient stock. Available: {medicine['stock_quantity']}, Required: {quantity}"
                }), 400

            # Deduct from stock
            new_stock = medicine['stock_quantity'] - quantity
            new_version = medicine['version'] + 1

            cursor.execute("""
                UPDATE medicines
                SET stock_quantity = %s,
                    version = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE medicine_id = %s
            """, (new_stock, new_version, medicine_id))

            # Log the dispensing
            cursor.execute("""
                INSERT INTO medicine_stock_log
                (medicine_id, change_amount, reason, prescription_id, performed_by,
                 previous_quantity, new_quantity)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                medicine_id,
                -quantity,
                reason,
                prescription_id,
                dispensed_by,
                medicine['stock_quantity'],
                new_stock
            ))

            conn.commit()
            cursor.close()
            close_db_connection(conn)

            return jsonify({
                'success': True,
                'message': 'Medicine dispensed successfully',
                'medicine_name': medicine['medicine_name'],
                'quantity_dispensed': quantity,
                'new_stock': new_stock
            }), 200

        except Exception as e:
            conn.rollback()
            cursor.close()
            close_db_connection(conn)
            raise e

    except Exception as e:
        logger.error(f"Error in direct dispense: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/reservation-summary', methods=['GET'])
@login_required
@role_required('pharmacist', 'admin')
def get_reservation_summary():
    """Get summary of all current reservations"""
    try:
        # Check if reservation system is active
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        if not has_reservation_system:
            return jsonify({
                'success': True,
                'summary': None,
                'message': 'Reservation system not active'
            }), 200

        query = """
            SELECT
                COUNT(*) as total_reservations,
                COALESCE(SUM(quantity), 0) as total_quantity_reserved,
                COUNT(DISTINCT medicine_id) as unique_medicines,
                COUNT(DISTINCT prescription_id) as unique_prescriptions,
                MIN(reserved_at) as oldest_reservation,
                ROUND(AVG(EXTRACT(EPOCH FROM (NOW() - reserved_at))/3600)::numeric, 2) as avg_hours_pending
            FROM prescription_items
            WHERE reservation_status = 'Reserved'
        """
        summary = execute_query(query, fetch_one=True)

        return jsonify({
            'success': True,
            'summary': dict(summary) if summary else None
        }), 200

    except Exception as e:
        logger.error(f"Error getting reservation summary: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/expire-old-reservations', methods=['POST'])
@login_required
@role_required('admin')
def expire_old_reservations():
    """
    Expire reservations older than specified hours
    (Admin only - typically run via cron job)

    Request JSON:
    {
        "hours_old": 24  // Optional, default 24
    }
    """
    try:
        data = request.get_json() or {}
        hours_old = data.get('hours_old', 24)

        # Check if reservation system is active
        check_query = """
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'prescription_items' AND column_name = 'reservation_status'
        """
        has_reservation_system = execute_query(check_query, fetch_one=True) is not None

        if not has_reservation_system:
            return jsonify({
                'success': True,
                'expired_count': 0,
                'message': 'Reservation system not active'
            }), 200

        conn = get_db_connection()
        conn.autocommit = False
        cursor = conn.cursor()

        try:
            expired_count = 0
            released_quantity = 0

            # Find and expire old reservations
            cursor.execute("""
                SELECT item_id, medicine_id, quantity
                FROM prescription_items
                WHERE reservation_status = 'Reserved'
                  AND reserved_at < NOW() - INTERVAL '%s hours'
                FOR UPDATE
            """, (hours_old,))

            items = cursor.fetchall()

            for item in items:
                # Release the reservation
                cursor.execute("""
                    UPDATE medicines
                    SET reserved_quantity = reserved_quantity - %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE medicine_id = %s
                """, (item['quantity'], item['medicine_id']))

                # Mark as expired
                cursor.execute("""
                    UPDATE prescription_items
                    SET reservation_status = 'Expired',
                        notes = COALESCE(notes || '; ', '') || 'Auto-expired after %s hours',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE item_id = %s
                """, (hours_old, item['item_id']))

                expired_count += 1
                released_quantity += item['quantity']

            conn.commit()
            cursor.close()
            close_db_connection(conn)

            logger.info(f"Expired {expired_count} reservations, released {released_quantity} units")

            return jsonify({
                'success': True,
                'expired_count': expired_count,
                'released_quantity': released_quantity,
                'message': f'Expired {expired_count} reservations older than {hours_old} hours'
            }), 200

        except Exception as e:
            conn.rollback()
            cursor.close()
            close_db_connection(conn)
            raise e

    except Exception as e:
        logger.error(f"Error expiring reservations: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
