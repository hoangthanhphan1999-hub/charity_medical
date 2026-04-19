"""
Database connection and utility functions
"""
import psycopg2
import psycopg2.extras
from config import Config
import logging

logger = logging.getLogger(__name__)


def get_db_connection():
    """
    Create and return a database connection.
    Uses RealDictCursor to return results as dictionaries.
    """
    try:
        conn = psycopg2.connect(
            host=Config.DATABASE_HOST,
            port=Config.DATABASE_PORT,
            database=Config.DATABASE_NAME,
            user=Config.DATABASE_USER,
            password=Config.DATABASE_PASSWORD,
            cursor_factory=psycopg2.extras.RealDictCursor
        )
        return conn
    except psycopg2.Error as e:
        logger.error(f"Database connection error: {e}")
        raise


def close_db_connection(conn):
    """Close database connection"""
    if conn:
        conn.close()


def init_db():
    """
    Initialize database with schema.
    This function should be called during first-time setup.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Read and execute schema file
        with open('database/schema.sql', 'r') as f:
            schema_sql = f.read()
            cursor.execute(schema_sql)

        conn.commit()
        cursor.close()
        close_db_connection(conn)

        logger.info("Database initialized successfully")
        return True

    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        return False


def seed_db():
    """
    Seed database with initial data.
    This function should be called after init_db for development/testing.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Read and execute seed file
        with open('database/seed.sql', 'r') as f:
            seed_sql = f.read()
            cursor.execute(seed_sql)

        conn.commit()
        cursor.close()
        close_db_connection(conn)

        logger.info("Database seeded successfully")
        return True

    except Exception as e:
        logger.error(f"Error seeding database: {e}")
        return False


def execute_query(query, params=None, fetch=True, fetch_one=False):
    """
    Execute a database query with proper error handling.

    Args:
        query: SQL query string
        params: Query parameters (tuple or dict)
        fetch: Whether to fetch results
        fetch_one: Whether to fetch only one result

    Returns:
        Query results or None
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(query, params)

        if fetch:
            if fetch_one:
                result = cursor.fetchone()
            else:
                result = cursor.fetchall()
        else:
            result = cursor.rowcount

        conn.commit()
        return result

    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        logger.error(f"Database query error: {e}")
        logger.error(f"Query: {query}")
        logger.error(f"Params: {params}")
        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            close_db_connection(conn)
