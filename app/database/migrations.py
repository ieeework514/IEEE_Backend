# app/database/migrations.py - Database migration utilities
from sqlalchemy import text, inspect
from app.database.connection import engine
import logging

logger = logging.getLogger(__name__)

def column_exists(conn, table_name, column_name):
    """Check if a column exists in a table"""
    try:
        inspector = inspect(engine)
        columns = [col['name'] for col in inspector.get_columns(table_name)]
        return column_name in columns
    except Exception:
        return False

def table_exists(conn, table_name):
    """Check if a table exists"""
    try:
        inspector = inspect(engine)
        return table_name in inspector.get_table_names()
    except Exception:
        return False

def run_migrations():
    """Add missing columns to existing tables"""
    with engine.begin() as conn:  # Use begin() for automatic transaction management
        try:
            # Convert role column from ENUM to VARCHAR for flexibility
            logger.info("Converting role column from ENUM to VARCHAR...")
            try:
                conn.execute(text("""
                    ALTER TABLE users 
                    MODIFY COLUMN `role` VARCHAR(20) NOT NULL DEFAULT 'user'
                """))
                logger.info("Converted role column to VARCHAR successfully")
            except Exception as e:
                logger.warning(f"Could not convert role column (may already be VARCHAR): {e}")
            
            # Convert status column from ENUM to VARCHAR
            logger.info("Converting status column from ENUM to VARCHAR...")
            try:
                conn.execute(text("""
                    ALTER TABLE users 
                    MODIFY COLUMN `status` VARCHAR(30) NOT NULL DEFAULT 'pending_verification'
                """))
                logger.info("Converted status column to VARCHAR successfully")
            except Exception as e:
                logger.warning(f"Could not convert status column (may already be VARCHAR): {e}")
            
            # Check if membership_type column exists
            if not column_exists(conn, 'users', 'membership_type'):
                logger.info("Adding membership_type column to users table...")
                conn.execute(text("""
                    ALTER TABLE users 
                    ADD COLUMN membership_type VARCHAR(20) NULL
                """))
                logger.info("Added membership_type column")
            else:
                logger.info("membership_type column already exists")
            
            # Check if ieee_membership_id column exists
            if not column_exists(conn, 'users', 'ieee_membership_id'):
                logger.info("Adding ieee_membership_id column to users table...")
                conn.execute(text("""
                    ALTER TABLE users 
                    ADD COLUMN ieee_membership_id VARCHAR(50) NULL
                """))
                logger.info("Added ieee_membership_id column")
            else:
                logger.info("ieee_membership_id column already exists")
            
            # Check if instagram_url column exists
            if not column_exists(conn, 'users', 'instagram_url'):
                logger.info("Adding instagram_url column to users table...")
                conn.execute(text("""
                    ALTER TABLE users 
                    ADD COLUMN instagram_url VARCHAR(512) NULL
                """))
                logger.info("Added instagram_url column")
            else:
                logger.info("instagram_url column already exists")
            
            # Check if is_public column exists in events table
            if table_exists(conn, 'events') and not column_exists(conn, 'events', 'is_public'):
                logger.info("Adding is_public column to events table...")
                conn.execute(text("""
                    ALTER TABLE events 
                    ADD COLUMN is_public BOOLEAN DEFAULT TRUE NOT NULL
                """))
                logger.info("Added is_public column")
            else:
                logger.info("is_public column already exists or events table doesn't exist")
            
            # Check if membership_codes table exists
            if not table_exists(conn, 'membership_codes'):
                logger.info("Creating membership_codes table...")
                conn.execute(text("""
                    CREATE TABLE membership_codes (
                        id INTEGER AUTO_INCREMENT PRIMARY KEY,
                        code VARCHAR(100) UNIQUE NOT NULL,
                        is_active BOOLEAN DEFAULT TRUE NOT NULL,
                        max_uses INTEGER NULL,
                        current_uses INTEGER DEFAULT 0 NOT NULL,
                        created_by INTEGER NOT NULL,
                        expires_at DATETIME NULL,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                        updated_at DATETIME NULL ON UPDATE CURRENT_TIMESTAMP,
                        FOREIGN KEY (created_by) REFERENCES users(id)
                    )
                """))
                conn.execute(text("CREATE INDEX ix_membership_codes_code ON membership_codes(code)"))
                logger.info("Created membership_codes table")
            else:
                logger.info("membership_codes table already exists")
            
            logger.info("Migrations completed successfully")
            
        except Exception as e:
            logger.error(f"Migration error: {e}")
            # Transaction will be rolled back automatically
            raise

