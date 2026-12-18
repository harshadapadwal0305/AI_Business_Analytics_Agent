
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, URL, text
from sqlalchemy.exc import SQLAlchemyError

# Load environment variables
load_dotenv()

# Read database details
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_PORT = os.getenv("DB_PORT")

# Check database configuration
if not all([DB_HOST, DB_NAME, DB_USER, DB_PASSWORD, DB_PORT]):
    raise ValueError("Please check database settings in .env file")

# Create database URL
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME
)

# Automatically configure SSL
if DB_HOST.lower() in ["localhost", "127.0.0.1", "::1"]:
    SSL_MODE = "disable"
else:
    SSL_MODE = "require"

# Create database engine
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    connect_args={
        "sslmode": SSL_MODE,
        "connect_timeout": 10
    }
)

# Check database connection
def test_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    except SQLAlchemyError as error:
        print("Database connection failed:", error)
        return False

# Get database connection
def get_db_connection():
    try:
        return engine.connect()

    except SQLAlchemyError as error:
        print("Database connection failed:", error)
        return None

# Close database engine
def close_database():
    engine.dispose()
