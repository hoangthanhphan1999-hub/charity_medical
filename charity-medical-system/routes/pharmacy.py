"""
Pharmacy interface API routes
"""
from flask import Blueprint, request, jsonify
from models.prescription import PharmacyQueue, Prescription
from models.medicine import Medicine
import logging

logger = logging.getLogger(__name__)

pharmacy_bp = Blueprint('pharmacy', __name__)


@pharmacy_bp.route('/api/pharmacy-queue', methods=['GET'])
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

        queue = PharmacyQueue.get_queue(status)

        return jsonify({
            'success': True,
            'queue': [dict(q) for q in queue] if queue else []
        }), 200

    except Exception as e:
        logger.error(f"Error getting pharmacy queue: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/pharmacy/dispense/<int:prescription_id>', methods=['POST'])
def dispense_prescription(prescription_id):
    """
    Mark prescription as dispensed

    Request JSON:
    {
        "printed_by": "Pharmacist Name",
        "notes": "Optional notes"
    }
    """
    try:
        data = request.get_json()

        printed_by = data.get('printed_by', 'Pharmacist')
        notes = data.get('notes')

        # Find the pharmacy queue entry
        from models.database import execute_query
        queue_query = """
            SELECT queue_id FROM pharmacy_print_queue
            WHERE prescription_id = %s
            AND status = 'Pending'
            LIMIT 1
        """
        queue_result = execute_query(queue_query, (prescription_id,), fetch_one=True)

        if not queue_result:
            return jsonify({'success': False, 'error': 'Prescription not found in pending queue'}), 404

        # Mark as printed/dispensed
        PharmacyQueue.mark_as_printed(queue_result['queue_id'], printed_by, notes)

        return jsonify({
            'success': True,
            'message': 'Prescription dispensed successfully'
        }), 200

    except Exception as e:
        logger.error(f"Error dispensing prescription: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@pharmacy_bp.route('/api/medicine/<int:medicine_id>/stock', methods=['PUT'])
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
