import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    """Application configuration class"""

    # Database Configuration
    DATABASE_HOST = os.getenv('DATABASE_HOST', 'localhost')
    DATABASE_PORT = os.getenv('DATABASE_PORT', '5432')
    DATABASE_NAME = os.getenv('DATABASE_NAME', 'charity_medical')
    DATABASE_USER = os.getenv('DATABASE_USER', 'postgres')
    DATABASE_PASSWORD = os.getenv('DATABASE_PASSWORD', 'postgres')

    # Build database URL
    DATABASE_URL = f"postgresql://{DATABASE_USER}:{DATABASE_PASSWORD}@{DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_NAME}"

    # Application Configuration
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    PORT = int(os.getenv('PORT', 5000))

    # Event Configuration
    EVENT_NAME = os.getenv('EVENT_NAME', 'Charity Medical Event 2026')
    AGE_THRESHOLD = int(os.getenv('AGE_THRESHOLD', 40))
    NUM_ULTRASOUND_ROOMS = int(os.getenv('NUM_ULTRASOUND_ROOMS', 5))
    NUM_DOCTORS = int(os.getenv('NUM_DOCTORS', 3))

    # AWS Configuration
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', '')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', '')
    AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
    S3_BACKUP_BUCKET = os.getenv('S3_BACKUP_BUCKET', 'charity-medical-backups')

    # Security Settings
    SESSION_COOKIE_SECURE = not DEBUG
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_NAME = 'charity_medical_session'
    PERMANENT_SESSION_LIFETIME = 86400  # 24 hours in seconds
    BCRYPT_LOG_ROUNDS = 12
    PASSWORD_MIN_LENGTH = 6

    # File Upload Settings
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = 'static/uploads'
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
