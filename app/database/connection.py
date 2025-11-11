from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool
import os
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("❌ DATABASE_URL environment variable is not set!")

# Extract database name
DB_NAME = DATABASE_URL.split("/")[-1].split("?")[0] if "/" in DATABASE_URL else "ieee_database"
BASE_URL = DATABASE_URL.rsplit("/", 1)[0]

logger.info(f"Connecting to: {BASE_URL.split('@')[1]}/***")

def create_database_if_not_exists():
    """Create the database if it doesn't exist"""
    try:
        # Connect to default mysql database first
        temp_engine = create_engine(
            BASE_URL + "/mysql",
            isolation_level="AUTOCOMMIT"
        )
        
        with temp_engine.connect() as conn:
            # Check if database exists
            result = conn.execute(
                text(f"SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = '{DB_NAME}'")
            )
            exists = result.fetchone()
            
            if not exists:
                # Create database with UTF-8 support
                conn.execute(
                    text(f"CREATE DATABASE `{DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                )
                logger.info(f"✅ Database '{DB_NAME}' created successfully")
            else:
                logger.info(f"✅ Database '{DB_NAME}' already exists")
        
        temp_engine.dispose()
        return True
        
    except Exception as e:
        logger.error(f"❌ Error with database: {e}")
        # Database might already exist, continue anyway
        return True

# Create database if needed
create_database_if_not_exists()

# Create main engine with full URL
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=30,
    pool_timeout=30,
    pool_recycle=3600,
    pool_pre_ping=True,  # Verify connections before using
    echo=False
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Test connection
try:
    with engine.connect() as conn:
        logger.info("✅ Database connection successful!")
except Exception as e:
    logger.error(f"❌ Database connection failed: {e}")

