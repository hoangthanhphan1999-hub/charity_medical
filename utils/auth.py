"""
Authentication and Authorization Utilities
Decorators and helpers for securing routes and logging activity
"""

from flask import session, redirect, url_for, request, jsonify
from functools import wraps
import logging

logger = logging.getLogger(__name__)


def login_required(f):
    """
    Decorator to require authentication for routes

    Usage:
        @app.route('/protected')
        @login_required
        def protected_route():
            return 'Protected content'
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            # For API routes, return 401 JSON response
            if request.path.startswith('/api/'):
                return jsonify({
                    'success': False,
                    'error': 'Authentication required'
                }), 401
            # For page routes, redirect to login
            return redirect(url_for('auth.login_page', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def role_required(*allowed_roles):
    """
    Decorator to require specific role(s) for routes

    Usage:
        @app.route('/admin-only')
        @login_required
        @role_required('admin')
        def admin_route():
            return 'Admin content'

        @app.route('/doctor-or-admin')
        @login_required
        @role_required('doctor', 'admin')
        def doctor_route():
            return 'Doctor content'
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                # Not authenticated
                if request.path.startswith('/api/'):
                    return jsonify({
                        'success': False,
                        'error': 'Authentication required'
                    }), 401
                return redirect(url_for('auth.login_page'))

            user_role = session.get('role')
            if user_role not in allowed_roles:
                # Authenticated but wrong role
                if request.path.startswith('/api/'):
                    return jsonify({
                        'success': False,
                        'error': 'Insufficient permissions'
                    }), 403
                return jsonify({
                    'success': False,
                    'error': f'Access denied. Required roles: {", ".join(allowed_roles)}'
                }), 403

            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_current_user():
    """
    Get current logged-in user information from session

    Returns:
        dict: User info if authenticated, None otherwise
    """
    if 'user_id' not in session:
        return None

    return {
        'user_id': session.get('user_id'),
        'username': session.get('username'),
        'full_name': session.get('full_name'),
        'role': session.get('role'),
        'doctor_id': session.get('doctor_id')  # Only set for doctor users
    }


def log_activity(action, entity_type=None, entity_id=None, details=None):
    """
    Helper function to log user activity

    Args:
        action: Action performed (e.g., 'login', 'patient_registered', 'medicine_updated')
        entity_type: Type of entity affected (e.g., 'patient', 'medicine', 'user')
        entity_id: ID of the entity affected
        details: Additional details about the action
    """
    if 'user_id' not in session:
        return

    try:
        from models.activity_log import ActivityLog
        ActivityLog.log_action(
            user_id=session['user_id'],
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=request.remote_addr
        )
    except Exception as e:
        logger.error(f"Failed to log activity: {e}")
