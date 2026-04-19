"""
User Model
Handles user authentication and management
"""

from models.database import execute_query
from werkzeug.security import generate_password_hash, check_password_hash
import logging

logger = logging.getLogger(__name__)


class User:
    """User authentication and management"""

    @staticmethod
    def create(username, password, full_name, role, email=None):
        """
        Create a new user with hashed password

        Args:
            username: Unique username
            password: Plain text password (will be hashed)
            full_name: Full name
            role: User role (admin, doctor, pharmacist, receptionist, ultrasound_tech, manager)
            email: Email address (optional)

        Returns:
            user_id of created user

        Raises:
            Exception if username already exists or invalid role
        """
        # Validate role
        valid_roles = ['admin', 'doctor', 'pharmacist', 'receptionist', 'ultrasound_tech', 'manager', 'blood_test_tech', 'org_manager']
        if role not in valid_roles:
            raise ValueError(f"Invalid role. Must be one of: {', '.join(valid_roles)}")

        # Hash password
        password_hash = generate_password_hash(password)

        # Insert user
        query = """
            INSERT INTO users (username, password_hash, full_name, email, role, is_active)
            VALUES (%s, %s, %s, %s, %s, TRUE)
            RETURNING user_id
        """
        result = execute_query(
            query,
            (username, password_hash, full_name, email, role),
            fetch_one=True
        )

        if result:
            logger.info(f"Created user: {username} (role: {role})")
            return result['user_id']
        return None

    @staticmethod
    def authenticate(username, password):
        """
        Authenticate user with username and password

        Args:
            username: Username
            password: Plain text password

        Returns:
            User dict if authentication successful, None otherwise
        """
        query = "SELECT * FROM users WHERE username = %s AND is_active = TRUE"
        user = execute_query(query, (username,), fetch_one=True)

        if user and check_password_hash(user['password_hash'], password):
            # Update last login
            execute_query(
                "UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE user_id = %s",
                (user['user_id'],),
                fetch=False
            )
            logger.info(f"User authenticated: {username}")
            return dict(user)

        logger.warning(f"Failed authentication attempt for username: {username}")
        return None

    @staticmethod
    def get_by_id(user_id):
        """Get user by ID"""
        query = "SELECT * FROM users WHERE user_id = %s"
        user = execute_query(query, (user_id,), fetch_one=True)
        return dict(user) if user else None

    @staticmethod
    def get_by_username(username):
        """Get user by username"""
        query = "SELECT * FROM users WHERE username = %s"
        user = execute_query(query, (username,), fetch_one=True)
        return dict(user) if user else None

    @staticmethod
    def get_all(active_only=True):
        """
        Get all users

        Args:
            active_only: If True, only return active users

        Returns:
            List of user dicts
        """
        if active_only:
            query = "SELECT * FROM users WHERE is_active = TRUE ORDER BY created_at DESC"
        else:
            query = "SELECT * FROM users ORDER BY created_at DESC"

        users = execute_query(query)
        return [dict(user) for user in users] if users else []

    @staticmethod
    def update(user_id, **fields):
        """
        Update user fields

        Args:
            user_id: User ID
            **fields: Fields to update (full_name, email, role, is_active)

        Returns:
            True if successful
        """
        # Allowed fields
        allowed_fields = ['full_name', 'email', 'role', 'is_active', 'must_change_password']

        # Filter to only allowed fields
        update_fields = {k: v for k, v in fields.items() if k in allowed_fields}

        if not update_fields:
            return False

        # Build SET clause
        set_clause = ', '.join([f"{k} = %s" for k in update_fields.keys()])
        values = list(update_fields.values())
        values.append(user_id)

        query = f"UPDATE users SET {set_clause}, updated_at = CURRENT_TIMESTAMP WHERE user_id = %s"
        execute_query(query, tuple(values), fetch=False)

        logger.info(f"Updated user {user_id}: {update_fields}")
        return True

    @staticmethod
    def update_password(user_id, new_password):
        """
        Update user password

        Args:
            user_id: User ID
            new_password: New plain text password

        Returns:
            True if successful
        """
        password_hash = generate_password_hash(new_password)
        query = """
            UPDATE users
            SET password_hash = %s, must_change_password = FALSE, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = %s
        """
        execute_query(query, (password_hash, user_id), fetch=False)
        logger.info(f"Password updated for user {user_id}")
        return True

    @staticmethod
    def delete(user_id):
        """
        Soft delete user (set is_active to FALSE)

        Args:
            user_id: User ID

        Returns:
            True if successful
        """
        query = "UPDATE users SET is_active = FALSE, updated_at = CURRENT_TIMESTAMP WHERE user_id = %s"
        execute_query(query, (user_id,), fetch=False)
        logger.info(f"Deleted (deactivated) user {user_id}")
        return True
