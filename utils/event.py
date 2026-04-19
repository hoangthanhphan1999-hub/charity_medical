"""
Event Helper Utility
Provides event context for all routes and models.

Every route/model calls get_active_event_id() or get_user_event_id()
to scope queries to the correct event.
"""

from flask import session
from models.database import execute_query
import logging

logger = logging.getLogger(__name__)

# Simple in-memory cache (cleared on event changes)
_event_cache = {}


def get_user_event_id():
    """
    Get the event_id for the current logged-in user.

    Priority:
    1. session['event_id'] — set when user selects/is assigned an event
    2. If user is in only one active event → auto-select it
    3. None if no event found (user needs to select one)
    """
    # Check session first
    event_id = session.get('event_id')
    if event_id:
        return event_id

    # Try to auto-detect from event_users
    user_id = session.get('user_id')
    if not user_id:
        return None

    query = """
        SELECT eu.event_id
        FROM event_users eu
        JOIN event_configuration ec ON eu.event_id = ec.config_id
        WHERE eu.user_id = %s
          AND eu.is_active = TRUE
          AND ec.is_active = TRUE
        ORDER BY ec.event_date DESC
    """
    results = execute_query(query, (user_id,))

    if results and len(results) == 1:
        # Only one active event for this user — auto-select
        event_id = results[0]['event_id']
        session['event_id'] = event_id
        # Also cache event name for header display
        event = get_active_event(event_id)
        if event:
            session['event_name'] = event.get('event_name', '')
        return event_id

    if results and len(results) > 1:
        # Multiple active events — user must choose (return None)
        return None

    # User not in any event — fall back to any active event
    return get_any_active_event_id()


def get_any_active_event_id():
    """
    Get any active event_id. Used as fallback for admin users
    who may not be explicitly assigned to events.
    """
    cache_key = 'any_active_event'
    if cache_key in _event_cache:
        return _event_cache[cache_key]

    query = """
        SELECT config_id FROM event_configuration
        WHERE is_active = TRUE
        ORDER BY event_date DESC
        LIMIT 1
    """
    result = execute_query(query, fetch_one=True)
    event_id = result['config_id'] if result else None

    if event_id:
        _event_cache[cache_key] = event_id

    return event_id


def get_active_event(event_id=None):
    """
    Get full event details.

    Args:
        event_id: Specific event ID, or None to use current user's event

    Returns:
        dict with event details (name, date, location, age_threshold, etc.)
    """
    if event_id is None:
        event_id = get_user_event_id()

    if not event_id:
        return None

    cache_key = f'event_{event_id}'
    if cache_key in _event_cache:
        return _event_cache[cache_key]

    query = "SELECT * FROM event_configuration WHERE config_id = %s"
    result = execute_query(query, (event_id,), fetch_one=True)

    if result:
        event = dict(result)
        _event_cache[cache_key] = event
        return event

    return None


def get_user_events(user_id=None):
    """
    Get all active events for a user.
    Used when user needs to select which event to work on.

    Args:
        user_id: User ID, or None to use session user

    Returns:
        List of event dicts
    """
    if user_id is None:
        user_id = session.get('user_id')

    if not user_id:
        return []

    query = """
        SELECT ec.*, eu.role_at_event
        FROM event_configuration ec
        JOIN event_users eu ON ec.config_id = eu.event_id
        WHERE eu.user_id = %s
          AND eu.is_active = TRUE
          AND ec.is_active = TRUE
        ORDER BY ec.event_date DESC
    """
    results = execute_query(query, (user_id,))
    return [dict(r) for r in results] if results else []


def get_all_events():
    """Get all events (for admin event management)."""
    query = """
        SELECT ec.*,
               o.org_name,
               (SELECT COUNT(*) FROM event_doctors ed WHERE ed.event_id = ec.config_id AND ed.is_active = TRUE) as doctor_count,
               (SELECT COUNT(*) FROM event_medicines em WHERE em.event_id = ec.config_id AND em.is_active = TRUE) as medicine_count,
               (SELECT COUNT(*) FROM event_ultrasound_rooms er WHERE er.event_id = ec.config_id AND er.is_active = TRUE) as room_count,
               (SELECT COUNT(*) FROM event_doctor_tables et WHERE et.event_id = ec.config_id AND et.is_active = TRUE) as table_count,
               (SELECT COUNT(*) FROM event_users eu WHERE eu.event_id = ec.config_id AND eu.is_active = TRUE) as staff_count,
               (SELECT COUNT(*) FROM patients p WHERE p.event_id = ec.config_id) as patient_count
        FROM event_configuration ec
        LEFT JOIN organizations o ON ec.org_id = o.org_id
        ORDER BY ec.event_date DESC
    """
    results = execute_query(query)
    return [dict(r) for r in results] if results else []


def get_event_org_id(event_id=None):
    """
    Get the org_id for an event. If the event belongs to an org,
    returns the org_id so stock operations use org_medicines.

    Returns:
        org_id if event has an org, None otherwise
    """
    if event_id is None:
        event_id = get_user_event_id()

    if not event_id:
        return None

    cache_key = f'event_org_{event_id}'
    if cache_key in _event_cache:
        return _event_cache[cache_key]

    query = "SELECT org_id FROM event_configuration WHERE config_id = %s"
    result = execute_query(query, (event_id,), fetch_one=True)
    org_id = result['org_id'] if result and result.get('org_id') else None

    _event_cache[cache_key] = org_id
    return org_id


def set_user_event(event_id):
    """
    Set the event_id in the user's session.
    Called when user selects which event to work on.
    """
    session['event_id'] = event_id
    # Also store event name for display
    event = get_active_event(event_id)
    if event:
        session['event_name'] = event['event_name']


def clear_event_cache():
    """Clear the event cache. Call when events are created/updated/activated."""
    global _event_cache
    _event_cache = {}


def require_event(f):
    """
    Decorator that ensures an event_id is available.
    If user has no event selected and is in multiple events, returns error.
    """
    from functools import wraps
    from flask import jsonify

    @wraps(f)
    def decorated_function(*args, **kwargs):
        event_id = get_user_event_id()
        if not event_id:
            # Check if user has multiple events to choose from
            events = get_user_events()
            if len(events) > 1:
                return jsonify({
                    'success': False,
                    'error': 'Please select an event first',
                    'events': events,
                    'needs_event_selection': True
                }), 400
            elif len(events) == 0:
                return jsonify({
                    'success': False,
                    'error': 'You are not assigned to any active event. Contact admin.'
                }), 403
        return f(*args, **kwargs)
    return decorated_function
