"""
Organization Management Routes

Admin endpoints for managing organizations and their medicine cabinets.
Org manager endpoints for self-service cabinet management.
"""
from flask import Blueprint, request, jsonify, session, render_template
from models.organization import Organization
from models.medicine import Medicine
from models.database import execute_query
from utils.auth import login_required, role_required
import logging

logger = logging.getLogger(__name__)

org_bp = Blueprint('organization', __name__)


# ============================================================================
# PAGE ROUTES
# ============================================================================

@org_bp.route('/admin/organizations')
@login_required
@role_required('admin')
def org_management_page():
    """Admin organization management page"""
    return render_template('admin/organizations.html')


@org_bp.route('/org/dashboard')
@login_required
@role_required('org_manager', 'admin')
def org_dashboard():
    """Org manager dashboard — view and refill their cabinet"""
    return render_template('org/dashboard.html')


# ============================================================================
# ADMIN: Organization CRUD
# ============================================================================

@org_bp.route('/org/api/organizations', methods=['GET'])
@login_required
@role_required('admin')
def get_organizations():
    """Get all organizations"""
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        orgs = Organization.get_all(active_only=active_only)
        return jsonify({
            'success': True,
            'organizations': [dict(o) for o in orgs] if orgs else []
        }), 200
    except Exception as e:
        logger.error(f"Error getting organizations: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/organizations', methods=['POST'])
@login_required
@role_required('admin')
def create_organization():
    """Create a new organization"""
    try:
        data = request.get_json()
        if not data.get('org_name'):
            return jsonify({'success': False, 'error': 'org_name is required'}), 400

        org_id = Organization.create(
            org_name=data['org_name'],
            description=data.get('description'),
            contact_person=data.get('contact_person'),
            contact_phone=data.get('contact_phone'),
            contact_email=data.get('contact_email')
        )

        return jsonify({
            'success': True,
            'org_id': org_id,
            'message': f"Organization '{data['org_name']}' created"
        }), 201
    except Exception as e:
        logger.error(f"Error creating organization: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/organizations/<int:org_id>', methods=['GET'])
@login_required
def get_organization(org_id):
    """Get organization details"""
    try:
        org = Organization.get_by_id(org_id)
        if not org:
            return jsonify({'success': False, 'error': 'Organization not found'}), 404
        return jsonify({'success': True, 'organization': dict(org)}), 200
    except Exception as e:
        logger.error(f"Error getting organization: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/organizations/<int:org_id>', methods=['PUT'])
@login_required
@role_required('admin')
def update_organization(org_id):
    """Update organization details"""
    try:
        data = request.get_json()
        Organization.update(org_id, **data)
        return jsonify({'success': True, 'message': 'Organization updated'}), 200
    except Exception as e:
        logger.error(f"Error updating organization: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/organizations/<int:org_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def delete_organization(org_id):
    """Soft-delete an organization"""
    try:
        Organization.update(org_id, is_active=False)
        return jsonify({'success': True, 'message': 'Organization deactivated'}), 200
    except Exception as e:
        logger.error(f"Error deleting organization: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# ADMIN: Organization Medicine Cabinet
# ============================================================================

@org_bp.route('/org/api/<int:org_id>/medicines', methods=['GET'])
@login_required
def get_org_medicines(org_id):
    """Get an org's medicine cabinet"""
    try:
        active_only = request.args.get('active_only', 'true').lower() == 'true'
        medicines = Organization.get_cabinet(org_id, active_only=active_only)
        return jsonify({
            'success': True,
            'medicines': [dict(m) for m in medicines] if medicines else []
        }), 200
    except Exception as e:
        logger.error(f"Error getting org medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/<int:org_id>/medicines', methods=['POST'])
@login_required
@role_required('admin', 'org_manager')
def add_org_medicines(org_id):
    """
    Add medicines to an org's cabinet.

    Request JSON:
    {
        "medicines": [
            {"medicine_id": 1, "stock_quantity": 500},
            {"medicine_id": 2, "stock_quantity": 200}
        ]
    }
    """
    try:
        # Org managers can only modify their own org
        if session.get('role') == 'org_manager' and session.get('org_id') != org_id:
            return jsonify({'success': False, 'error': 'Access denied'}), 403

        data = request.get_json()
        if not data.get('medicines'):
            return jsonify({'success': False, 'error': 'medicines list required'}), 400

        Organization.add_medicines_bulk(org_id, data['medicines'])

        return jsonify({
            'success': True,
            'message': f"Added {len(data['medicines'])} medicines to cabinet"
        }), 200
    except Exception as e:
        logger.error(f"Error adding org medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/<int:org_id>/medicines/<int:medicine_id>/stock', methods=['PUT'])
@login_required
@role_required('admin', 'org_manager')
def update_org_medicine_stock(org_id, medicine_id):
    """
    Update stock for a specific medicine in the org's cabinet.

    Request JSON:
    {
        "stock_quantity": 1000,       // Set absolute quantity
        // OR
        "change_amount": 500,         // Add/subtract relative amount
        "reason": "Refill for next event"
    }
    """
    try:
        if session.get('role') == 'org_manager' and session.get('org_id') != org_id:
            return jsonify({'success': False, 'error': 'Access denied'}), 403

        data = request.get_json()
        performed_by = session.get('full_name', 'Unknown')
        reason = data.get('reason', 'Stock adjustment')

        if 'stock_quantity' in data:
            Organization.set_stock(org_id, medicine_id, data['stock_quantity'], reason, performed_by)
        elif 'change_amount' in data:
            Organization.update_stock(org_id, medicine_id, data['change_amount'], reason, performed_by)
        else:
            return jsonify({'success': False, 'error': 'stock_quantity or change_amount required'}), 400

        return jsonify({'success': True, 'message': 'Stock updated'}), 200
    except Exception as e:
        logger.error(f"Error updating org medicine stock: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/<int:org_id>/medicines/<int:medicine_id>', methods=['DELETE'])
@login_required
@role_required('admin')
def remove_org_medicine(org_id, medicine_id):
    """Remove a medicine from org cabinet"""
    try:
        Organization.remove_medicine(org_id, medicine_id)
        return jsonify({'success': True, 'message': 'Medicine removed from cabinet'}), 200
    except Exception as e:
        logger.error(f"Error removing org medicine: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/<int:org_id>/stock-log', methods=['GET'])
@login_required
def get_org_stock_log(org_id):
    """Get stock change log for an org's cabinet"""
    try:
        limit = request.args.get('limit', 50, type=int)
        log = Organization.get_stock_log(org_id, limit=limit)
        return jsonify({
            'success': True,
            'log': [dict(l) for l in log] if log else []
        }), 200
    except Exception as e:
        logger.error(f"Error getting org stock log: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# ORG MANAGER: Self-service endpoints
# ============================================================================

@org_bp.route('/org/api/my-cabinet', methods=['GET'])
@login_required
@role_required('org_manager')
def get_my_cabinet():
    """Get the logged-in org manager's cabinet"""
    try:
        org_id = session.get('org_id')
        if not org_id:
            return jsonify({'success': False, 'error': 'Not linked to an organization'}), 403

        org = Organization.get_by_id(org_id)
        medicines = Organization.get_cabinet(org_id)

        return jsonify({
            'success': True,
            'organization': dict(org) if org else None,
            'medicines': [dict(m) for m in medicines] if medicines else []
        }), 200
    except Exception as e:
        logger.error(f"Error getting my cabinet: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@org_bp.route('/org/api/my-cabinet/<int:medicine_id>/refill', methods=['PUT'])
@login_required
@role_required('org_manager')
def refill_my_cabinet(medicine_id):
    """
    Refill a medicine in the org manager's own cabinet.

    Request JSON:
    {
        "quantity": 500,
        "reason": "Purchased from supplier"
    }
    """
    try:
        org_id = session.get('org_id')
        if not org_id:
            return jsonify({'success': False, 'error': 'Not linked to an organization'}), 403

        data = request.get_json()
        quantity = data.get('quantity')
        if not quantity or quantity <= 0:
            return jsonify({'success': False, 'error': 'Positive quantity required'}), 400

        reason = data.get('reason', 'Refill by org manager')
        performed_by = session.get('full_name', 'Org Manager')

        new_stock = Organization.update_stock(org_id, medicine_id, quantity, reason, performed_by)

        return jsonify({
            'success': True,
            'message': f'Refilled {quantity} units',
            'new_stock': new_stock
        }), 200
    except Exception as e:
        logger.error(f"Error refilling cabinet: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================================
# ADMIN: Master medicine list (for adding to org cabinets)
# ============================================================================

@org_bp.route('/org/api/master/medicines', methods=['GET'])
@login_required
@role_required('admin', 'org_manager')
def get_master_medicines():
    """Get all medicines from master catalog (for selection when adding to cabinet)"""
    try:
        query = "SELECT medicine_id, medicine_name, description, unit FROM medicines ORDER BY medicine_name"
        medicines = execute_query(query)
        return jsonify({
            'success': True,
            'medicines': [dict(m) for m in medicines] if medicines else []
        }), 200
    except Exception as e:
        logger.error(f"Error getting master medicines: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
