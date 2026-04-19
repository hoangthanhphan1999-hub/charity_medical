"""
Charity Medical Screening System - Main Application
Flask web application for managing medical screening events
"""
from flask import Flask, render_template, send_from_directory, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from config import Config
import logging
import logging.handlers
import os

# ─────────────────────────────────────────────
# Logging: console + rotating file
# ─────────────────────────────────────────────
os.makedirs('logs', exist_ok=True)

_log_level = logging.DEBUG if Config.DEBUG else logging.INFO
_log_format = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'

logging.basicConfig(level=_log_level, format=_log_format)

# Rotating file: 10 MB per file, keep 7 backups (~70 MB max)
_file_handler = logging.handlers.RotatingFileHandler(
    'logs/app.log',
    maxBytes=10 * 1024 * 1024,
    backupCount=7,
    encoding='utf-8'
)
_file_handler.setFormatter(logging.Formatter(_log_format))
_file_handler.setLevel(_log_level)
logging.getLogger().addHandler(_file_handler)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# Flask app
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)

# Enable CORS
CORS(app)

# Rate limiter — uses client IP as the key.
# Storage is in-memory by default (fine for a single-process event server).
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=[],          # no global limit; apply per-route only
    storage_uri='memory://',
)

# ─────────────────────────────────────────────
# Blueprints
# ─────────────────────────────────────────────
from routes.patient import patient_bp
from routes.doctor import doctor_bp
from routes.ultrasound import ultrasound_bp
from routes.pharmacy import pharmacy_bp
from routes.dashboard import dashboard_bp
from routes.auth import auth_bp, login  # import login function for limiter
from routes.admin import admin_bp
from routes.blood_test import blood_test_bp
from routes.organization import org_bp

app.register_blueprint(patient_bp)
app.register_blueprint(doctor_bp)
app.register_blueprint(ultrasound_bp)
app.register_blueprint(pharmacy_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(blood_test_bp)
app.register_blueprint(org_bp)

# Apply rate limit to the login endpoint:
# max 10 attempts per minute per IP — prevents brute-force attacks.
limiter.limit("10 per minute", error_message="Too many login attempts. Please wait a minute.")(login)

# ─────────────────────────────────────────────
# Frontend page routes
# ─────────────────────────────────────────────
from utils.auth import login_required, role_required
from flask import session, redirect, url_for


@app.route('/')
def index():
    """Landing page — redirect based on authentication"""
    if 'user_id' not in session:
        return redirect(url_for('auth.login_page'))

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


@app.route('/receptionist')
@login_required
@role_required('admin', 'receptionist')
def receptionist():
    return render_template('receptionist.html')


@app.route('/doctor')
@login_required
@role_required('admin', 'doctor')
def doctor():
    return render_template('doctor.html')


@app.route('/ultrasound')
@login_required
@role_required('admin', 'ultrasound_tech')
def ultrasound():
    return render_template('ultrasound.html')


@app.route('/pharmacy')
@login_required
@role_required('admin', 'pharmacist')
def pharmacy():
    return render_template('pharmacy.html')


@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')


@app.route('/blood-test')
@login_required
@role_required('admin', 'blood_test_tech')
def blood_test():
    return render_template('blood_test.html')


@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory('static', filename)


# ─────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────
@app.route('/health')
def health_check():
    try:
        from models.database import get_db_connection, close_db_connection
        conn = get_db_connection()
        close_db_connection(conn)
        return {'status': 'healthy', 'database': 'connected'}, 200
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {'status': 'unhealthy', 'error': str(e)}, 500


# ─────────────────────────────────────────────
# Error handlers
# ─────────────────────────────────────────────
@app.errorhandler(404)
def not_found(error):
    return jsonify({'success': False, 'error': 'Endpoint not found'}), 404


@app.errorhandler(429)
def rate_limit_exceeded(error):
    return jsonify({'success': False, 'error': str(error.description)}), 429


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'success': False, 'error': 'Internal server error'}), 500


@app.errorhandler(Exception)
def handle_exception(e):
    logger.error(f"Unhandled exception: {e}", exc_info=True)
    return jsonify({'success': False, 'error': 'An unexpected error occurred'}), 500


# ─────────────────────────────────────────────
# CLI commands
# ─────────────────────────────────────────────
@app.cli.command()
def init_db():
    """Initialize the database with schema"""
    from models.database import init_db as init_database
    logger.info("Initializing database...")
    if init_database():
        logger.info("Database initialized successfully!")
    else:
        logger.error("Database initialization failed")


@app.cli.command()
def seed_db():
    """Seed the database with sample data"""
    from models.database import seed_db as seed_database
    logger.info("Seeding database...")
    if seed_database():
        logger.info("Database seeded successfully!")
    else:
        logger.error("Database seeding failed")


@app.cli.command()
def create_admin():
    """Create default admin user"""
    from models.user import User
    from getpass import getpass

    print("Creating admin user...")
    username = input("Username (default: admin): ") or "admin"
    password = getpass("Password (default: admin123): ") or "admin123"
    full_name = input("Full Name (default: System Administrator): ") or "System Administrator"
    email = input("Email (optional): ") or None

    try:
        user_id = User.create(username, password, full_name, 'admin', email)
        print(f"Admin user created successfully! User ID: {user_id}")
        print(f"  Username: {username}")
        print("  Please change the password after first login.")
    except Exception as e:
        print(f"Error creating admin user: {e}")


if __name__ == '__main__':
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)

    logger.info(f"Starting Charity Medical Screening System on port {Config.PORT}")
    logger.info(f"Debug mode: {Config.DEBUG}")
    logger.info(f"Age threshold: {Config.AGE_THRESHOLD}")

    app.run(
        host='0.0.0.0',
        port=Config.PORT,
        debug=Config.DEBUG
    )
