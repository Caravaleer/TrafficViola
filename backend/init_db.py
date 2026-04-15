"""
Database Initialization Script - Phase 3
Purpose: Initialize PostgreSQL database, create tables, and seed default data.

Usage:
    python init_db.py
    
Or with custom database URL:
    DATABASE_URL="postgresql://user:pass@host/dbname" python init_db.py
"""

import os
import sys
import logging
from datetime import datetime, timezone

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import OperationalError, ProgrammingError

from database import Base, User, Violation, ViolationType, ViolationSeverity
from auth import PasswordManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database configuration
DEFAULT_DB_URL = "postgresql://postgres:password@localhost:5432/traffic_violations_db"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DB_URL)


def check_database_connection(db_url: str) -> bool:
    """
    Test database connection and accessibility.
    """
    logger.info(f"Checking database connection: {db_url.split('@')[1] if '@' in db_url else db_url}")
    
    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("✓ Database connection successful")
        return True
    except OperationalError as e:
        logger.error(f"✗ Cannot connect to database: {str(e)}")
        logger.error("  Make sure PostgreSQL is running and credentials are correct")
        return False
    except Exception as e:
        logger.error(f"✗ Unexpected error: {str(e)}")
        return False


def create_tables(db_url: str) -> bool:
    """
    Create all database tables.
    """
    logger.info("Creating database tables...")
    
    try:
        engine = create_engine(db_url)
        
        # Check existing tables
        inspector = inspect(engine)
        existing_tables = inspector.get_table_names()
        
        if existing_tables:
            logger.warning(f"Found existing tables: {', '.join(existing_tables)}")
            response = input("Drop existing tables and recreate? (y/n): ").strip().lower()
            if response == 'y':
                Base.metadata.drop_all(bind=engine)
                logger.info("Dropped existing tables")
            else:
                logger.info("Keeping existing tables, adding new columns if needed")
        
        # Create tables
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables created successfully")
        
        # Show table info
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        logger.info(f"Tables created: {', '.join(tables)}")
        
        return True
        
    except Exception as e:
        logger.error(f"✗ Failed to create tables: {str(e)}")
        return False


def seed_default_data(db_url: str) -> bool:
    """
    Create default users and violation types.
    """
    logger.info("Seeding default data...")
    
    try:
        engine = create_engine(db_url)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        # Check if admin already exists
        admin_exists = db.query(User).filter(User.username == "admin").first()
        if admin_exists:
            logger.info("✓ Admin user already exists")
            db.close()
            return True
        
        # Create admin user
        admin_password = os.getenv("ADMIN_PASSWORD", "admin@123")
        admin_user = User(
            username="admin",
            email="admin@traffic.local",
            full_name="System Administrator",
            hashed_password=PasswordManager.hash_password(admin_password),
            role="admin",
            is_active=True
        )
        
        # Create operator user
        operator_password = os.getenv("OPERATOR_PASSWORD", "operator@123")
        operator_user = User(
            username="operator",
            email="operator@traffic.local",
            full_name="Traffic Operator",
            hashed_password=PasswordManager.hash_password(operator_password),
            role="operator",
            is_active=True
        )
        
        # Create viewer user
        viewer_password = os.getenv("VIEWER_PASSWORD", "viewer@123")
        viewer_user = User(
            username="viewer",
            email="viewer@traffic.local",
            full_name="Traffic Analyst",
            hashed_password=PasswordManager.hash_password(viewer_password),
            role="viewer",
            is_active=True
        )
        
        db.add_all([admin_user, operator_user, viewer_user])
        db.commit()
        
        logger.info("✓ Default users created:")
        logger.info("  - admin / admin@123")
        logger.info("  - operator / operator@123")
        logger.info("  - viewer / viewer@123")
        logger.info("\n⚠️  IMPORTANT: Change default passwords in production!")
        
        db.close()
        return True
        
    except Exception as e:
        logger.error(f"✗ Failed to seed data: {str(e)}")
        return False


def verify_schema(db_url: str) -> bool:
    """
    Verify database schema is correct.
    """
    logger.info("Verifying database schema...")
    
    try:
        engine = create_engine(db_url)
        inspector = inspect(engine)
        
        tables = inspector.get_table_names()
        required_tables = ['user', 'violation', 'session']
        
        for table in required_tables:
            if table not in tables:
                logger.error(f"✗ Missing table: {table}")
                return False
        
        logger.info(f"✓ All required tables found: {', '.join(required_tables)}")
        
        # Check columns
        user_columns = [col['name'] for col in inspector.get_columns('user')]
        if 'username' not in user_columns or 'hashed_password' not in user_columns:
            logger.error("✗ User table missing required columns")
            return False
        
        logger.info("✓ Schema verification passed")
        return True
        
    except Exception as e:
        logger.error(f"✗ Schema verification failed: {str(e)}")
        return False


def main():
    """
    Main initialization routine.
    """
    logger.info("=" * 80)
    logger.info("Traffic Violation Detection Database Initialization")
    logger.info("=" * 80)
    
    # Step 1: Check connection
    logger.info("\n[1/4] Testing database connection...")
    if not check_database_connection(DATABASE_URL):
        logger.error("\nAborted: Cannot connect to database")
        sys.exit(1)
    
    # Step 2: Create tables
    logger.info("\n[2/4] Creating database tables...")
    if not create_tables(DATABASE_URL):
        logger.error("\nAborted: Failed to create tables")
        sys.exit(1)
    
    # Step 3: Seed default data
    logger.info("\n[3/4] Seeding default users...")
    if not seed_default_data(DATABASE_URL):
        logger.error("\nAborted: Failed to seed data")
        sys.exit(1)
    
    # Step 4: Verify schema
    logger.info("\n[4/4] Verifying schema...")
    if not verify_schema(DATABASE_URL):
        logger.error("\nAborted: Schema verification failed")
        sys.exit(1)
    
    # Success
    logger.info("\n" + "=" * 80)
    logger.info("✓ Database initialization completed successfully!")
    logger.info("=" * 80)
    logger.info("\nNext steps:")
    logger.info("  1. Start the backend server:")
    logger.info("     python main.py")
    logger.info("  2. Access API documentation:")
    logger.info("     http://localhost:8000/api/docs")
    logger.info("  3. Login with admin account:")
    logger.info("     Username: admin")
    logger.info("     Password: admin@123")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
