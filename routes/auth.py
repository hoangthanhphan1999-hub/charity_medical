"""
Authentication Routes
Login, logout, and session management
"""

from flask import Blueprint, request, jsonify, session, render_template, redirect, url_for
from models.user import User
from models.activity_log import ActivityLog
from werkzeug.security import check_password_hash
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET'])
def login_page():
    """Render login page"""
    if 'user_id' in session:
        # Already logged in, redirect based on role
        role = session.get('role')
        if role == 'admin':
            return redirect('/admin/dashboard')
        elif role == 'receptionist':
            return redirect('/receptionist')
        elif role == 'doctor':
            return redirect('/doctor')
        elif role == 'pharmacist':
            return redirect('/pharmacy')
        elif role == 'ultrasound_tech':
            return redirect('/ultrasound')
        elif role == 'blood_test_tech':
            return redirect('/blood-test')
        elif role == 'org_manager':
            return redirect('/org/dashboard')
        else:
            return redirect('/dashboard')

    return render_template('login.html')


@auth_bp.route('/api/login', methods=['POST'])
def login():
    """
    Login endpoint
    Request: {"username": "user", "password": "pass"}
    """
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'success': False, 'error': 'Username and password required'}), 400

    # Authenticate user
    user = User.authenticate(username, password)

    if not user:
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401

    if not user['is_active']:
        return jsonify({'success': False, 'error': 'Account disabled'}), 403

    # Set session
    session.clear()
    session['user_id'] = user['user_id']
    session['username'] = user['username']
    session['role'] = user['role']
    session['full_name'] = user['full_name']
    session.permanent = True

    # Get doctor_id if user is a doctor
    doctor_id = None
    if user['role'] == 'doctor':
        from models.database import execute_query
        doctor = execute_query(
            "SELECT doctor_id FROM doctors WHERE user_id = %s",
            (user['user_id'],),
            fetch_one=True
        )
        if doctor:
            doctor_id = doctor['doctor_id']
            session['doctor_id'] = doctor_id

    # Set org_id if user belongs to an organization
    if user.get('org_id'):
        session['org_id'] = user['org_id']

    # Log activity
    ActivityLog.log_action(user['user_id'], 'login', ip_address=request.remote_addr)

    logger.info(f"User logged in: {username} (role: {user['role']})")

    return jsonify({
        'success': True,
        'user': {
            'user_id': user['user_id'],
            'username': user['username'],
            'full_name': user['full_name'],
            'role': user['role'],
            'doctor_id': doctor_id,
            'must_change_password': user.get('must_change_password', False)
        }
    }), 200


@auth_bp.route('/api/logout', methods=['POST'])
def logout():
    """Logout endpoint"""
    if 'user_id' in session:
        try:
            ActivityLog.log_action(session['user_id'], 'logout', ip_address=request.remote_addr)
            logger.info(f"User logged out: {session.get('username')}")
        except Exception as e:
            logger.error(f"Failed to log logout activity: {e}")

    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'}), 200


@auth_bp.route('/api/me', methods=['GET'])
def get_current_user():
    """Get current logged-in user info"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not authenticated'}), 401

    user = User.get_by_id(session['user_id'])
    if not user:
        session.clear()
        return jsonify({'success': False, 'error': 'User not found'}), 404

    return jsonify({
        'success': True,
        'user': {
            'user_id': user['user_id'],
            'username': user['username'],
            'full_name': user['full_name'],
            'role': user['role'],
            'email': user.get('email'),
            'doctor_id': session.get('doctor_id')
        }
    }), 200


@auth_bp.route('/api/change-password', methods=['POST'])
def change_password():
    """Change password endpoint"""
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not authenticated'}), 401

    data = request.get_json()
    current_password = data.get('current_password')
    new_password = data.get('new_password')

    if not current_password or not new_password:
        return jsonify({'success': False, 'error': 'Both passwords required'}), 400

    # Verify current password
    user = User.get_by_id(session['user_id'])
    if not check_password_hash(user['password_hash'], current_password):
        return jsonify({'success': False, 'error': 'Current password incorrect'}), 401

    # Update password
    User.update_password(session['user_id'], new_password)

    # Log activity
    ActivityLog.log_action(session['user_id'], 'password_changed', ip_address=request.remote_addr)

    return jsonify({'success': True, 'message': 'Password changed successfully'}), 200
