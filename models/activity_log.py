"""
Activity Log Model
Audit trail for user actions
"""

from models.database import execute_query
import logging

logger = logging.getLogger(__name__)


class ActivityLog:
    """Activity logging for audit trail"""

    @staticmethod
    def log_action(user_id, action, entity_type=None, entity_id=None, details=None, ip_address=None):
        """
        Log a user action

        Args:
            user_id: ID of user performing action
            action: Action performed (e.g., 'login', 'patient_registered')
            entity_type: Type of entity (e.g., 'patient', 'medicine', 'user')
            entity_id: ID of entity affected
            details: Additional details about the action
            ip_address: IP address of user

        Returns:
            log_id of created log entry
        """
        query = """
            INSERT INTO activity_log (user_id, action, entity_type, entity_id, details, ip_address)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING log_id
        """
        result = execute_query(
            query,
            (user_id, action, entity_type, entity_id, details, ip_address),
            fetch_one=True
        )

        if result:
            return result['log_id']
        return None

    @staticmethod
    def get_recent(limit=100, user_id=None):
        """
        Get recent activity logs

        Args:
            limit: Maximum number of logs to return
            user_id: Filter by user_id (optional)

        Returns:
            List of activity log dicts with user information
        """
        if user_id:
            query = """
                SELECT al.*, u.username, u.full_name
                FROM activity_log al
                LEFT JOIN users u ON al.user_id = u.user_id
                WHERE al.user_id = %s
                ORDER BY al.created_at DESC
                LIMIT %s
            """
            logs = execute_query(query, (user_id, limit))
        else:
            query = """
                SELECT al.*, u.username, u.full_name
                FROM activity_log al
                LEFT JOIN users u ON al.user_id = u.user_id
                ORDER BY al.created_at DESC
                LIMIT %s
            """
            logs = execute_query(query, (limit,))

        return [dict(log) for log in logs] if logs else []

    @staticmethod
    def get_by_user(user_id, limit=50):
        """
        Get activity logs for a specific user

        Args:
            user_id: User ID
            limit: Maximum number of logs to return

        Returns:
            List of activity log dicts
        """
        query = """
            SELECT al.*, u.username, u.full_name
            FROM activity_log al
            LEFT JOIN users u ON al.user_id = u.user_id
            WHERE al.user_id = %s
            ORDER BY al.created_at DESC
            LIMIT %s
        """
        logs = execute_query(query, (user_id, limit))
        return [dict(log) for log in logs] if logs else []

    @staticmethod
    def get_by_entity(entity_type, entity_id, limit=50):
        """
        Get activity logs for a specific entity

        Args:
            entity_type: Type of entity (e.g., 'patient', 'medicine')
            entity_id: Entity ID
            limit: Maximum number of logs to return

        Returns:
            List of activity log dicts
        """
        query = """
            SELECT al.*, u.username, u.full_name
            FROM activity_log al
            LEFT JOIN users u ON al.user_id = u.user_id
            WHERE al.entity_type = %s AND al.entity_id = %s
            ORDER BY al.created_at DESC
            LIMIT %s
        """
        logs = execute_query(query, (entity_type, entity_id, limit))
        return [dict(log) for log in logs] if logs else []
