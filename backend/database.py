import os
from datetime import datetime
import uuid
from urllib.parse import urlparse
from pathlib import Path
from dotenv import load_dotenv

# CRITICAL: Load environment variables BEFORE any database initialization logic
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

# Determine which database to use based on environment
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    # PostgreSQL (for production/Auth)
    import psycopg2
    from psycopg2.extras import RealDictCursor
    
    def get_db_connection():
        """Get PostgreSQL connection"""
        result = urlparse(DATABASE_URL)
        connection = psycopg2.connect(
            database=result.path[1:],
            user=result.username,
            password=result.password,
            host=result.hostname,
            port=result.port
        )
        return connection
    
    def init_db():
        """Initialize PostgreSQL tables with User Auth schemas"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Enable pgvector extension
            cursor.execute('CREATE EXTENSION IF NOT EXISTS vector;')
            
            # Users Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT valid_email CHECK (email ~* '^[A-Za-z0-9._%%-]+@[A-Za-z0-9.-]+\\.[A-Za-z]+$'),
                    CONSTRAINT password_not_empty CHECK (length(password_hash) > 0)
                )
            ''')
            
            # Documents Table (Links to User)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    filename TEXT NOT NULL,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Conversations Table (Links to User and Document)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id SERIAL PRIMARY KEY,
                    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    pdf_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    question TEXT NOT NULL,
                    answer TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            conn.commit()
else:
    # SQLite (for local development fallback)
    import sqlite3
    
    def get_db_connection():
        """Get SQLite connection"""
        connection = sqlite3.connect("documents.db")
        connection.row_factory = sqlite3.Row
        return connection
    
    def init_db():
        """Initialize SQLite tables (Warning: Not full POSTGRES schema for constraints, testing only)"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    pdf_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (pdf_id) REFERENCES documents(id) ON DELETE CASCADE
                )
            ''')
            conn.commit()

# Initialize database on import
init_db()


# ===================== USER METHODS =====================
def create_user(email, password_hash):
    user_id = str(uuid.uuid4())
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if DATABASE_URL:
            # For PG, default UUID creation is handled if we pass None or don't pass ID, 
            # but let's pass generated UUID to remain uniform with SQLite fetch calls
            cursor.execute(
                "INSERT INTO users (id, email, password_hash) VALUES (%s, %s, %s)",
                (user_id, email, password_hash)
            )
        else:
            cursor.execute(
                "INSERT INTO users (id, email, password_hash) VALUES (?, ?, ?)",
                (user_id, email, password_hash)
            )
        conn.commit()
    return user_id

def get_user_by_email(email):
    with get_db_connection() as conn:
        if DATABASE_URL:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        else:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = cursor.fetchone()
        return dict(row) if row else None


# ===================== DOCUMENT METHODS =====================
def insert_document(user_id, filename):
    """Insert a new document record linked to a user."""
    doc_id = str(uuid.uuid4())
    upload_date = datetime.now()
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if DATABASE_URL:
            cursor.execute(
                "INSERT INTO documents (id, user_id, filename, upload_date) VALUES (%s, %s, %s, %s)",
                (doc_id, user_id, filename, upload_date)
            )
        else:
            cursor.execute(
                "INSERT INTO documents (id, user_id, filename, upload_date) VALUES (?, ?, ?, ?)",
                (doc_id, user_id, filename, upload_date)
            )
        conn.commit()
    return doc_id

def fetch_documents(user_id):
    """Fetch only documents belonging to the user."""
    with get_db_connection() as conn:
        if DATABASE_URL:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM documents WHERE user_id = %s", (user_id,))
            return [dict(row) for row in cursor.fetchall()]
        else:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents WHERE user_id = ?", (user_id,))
            return [dict(row) for row in cursor.fetchall()]


# ===================== CONVERSATION METHODS =====================
def insert_conversation(user_id, pdf_id, question, answer):
    """Insert a conversation entry related to a specific PDF and USER."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if DATABASE_URL:
            cursor.execute(
                "INSERT INTO conversations (user_id, pdf_id, question, answer, timestamp) VALUES (%s, %s, %s, %s, %s)",
                (user_id, pdf_id, question, answer, datetime.now())
            )
        else:
            cursor.execute(
                "INSERT INTO conversations (user_id, pdf_id, question, answer, timestamp) VALUES (?, ?, ?, ?, ?)",
                (user_id, pdf_id, question, answer, datetime.now())
            )
        conn.commit()

def fetch_conversations(user_id, pdf_id):
    """Fetch conversation history for a specific PDF, strictly verifying user ownership."""
    with get_db_connection() as conn:
        if DATABASE_URL:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute(
                "SELECT question, answer, timestamp FROM conversations WHERE user_id = %s AND pdf_id = %s ORDER BY timestamp",
                (user_id, pdf_id)
            )
            return [dict(row) for row in cursor.fetchall()]
        else:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT question, answer, timestamp FROM conversations WHERE user_id = ? AND pdf_id = ? ORDER BY timestamp",
                (user_id, pdf_id)
            )
            return [dict(row) for row in cursor.fetchall()]
