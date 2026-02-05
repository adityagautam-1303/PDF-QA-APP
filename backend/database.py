import os
from datetime import datetime
import uuid
from urllib.parse import urlparse

# Determine which database to use based on environment
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    # PostgreSQL (for production)
    import psycopg2
    from psycopg2.extras import RealDictCursor
    
    def get_db_connection():
        """Get PostgreSQL connection"""
        # Parse DATABASE_URL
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
        """Initialize PostgreSQL tables"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id SERIAL PRIMARY KEY,
                    pdf_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (pdf_id) REFERENCES documents(id) ON DELETE CASCADE
                )
            ''')
            conn.commit()
else:
    # SQLite (for local development)
    import sqlite3
    
    def get_db_connection():
        """Get SQLite connection"""
        connection = sqlite3.connect("documents.db")
        connection.row_factory = sqlite3.Row
        return connection
    
    def init_db():
        """Initialize SQLite tables"""
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pdf_id TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (pdf_id) REFERENCES documents(id) ON DELETE CASCADE
                )
            ''')
            conn.commit()

# Initialize database on import
init_db()


def insert_document(filename):
    """Insert a new document record with a unique ID into the database."""
    doc_id = str(uuid.uuid4())
    upload_date = datetime.now()
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if DATABASE_URL:
            # PostgreSQL
            cursor.execute(
                "INSERT INTO documents (id, filename, upload_date) VALUES (%s, %s, %s)",
                (doc_id, filename, upload_date)
            )
        else:
            # SQLite
            cursor.execute(
                "INSERT INTO documents (id, filename, upload_date) VALUES (?, ?, ?)",
                (doc_id, filename, upload_date)
            )
        conn.commit()
    return doc_id


def fetch_documents():
    """Fetch all documents from the database as a list of dictionaries."""
    with get_db_connection() as conn:
        if DATABASE_URL:
            # PostgreSQL
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM documents")
            return [dict(row) for row in cursor.fetchall()]
        else:
            # SQLite
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents")
            return [dict(row) for row in cursor.fetchall()]


def insert_conversation(pdf_id, question, answer):
    """Insert a conversation entry related to a specific PDF."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        if DATABASE_URL:
            # PostgreSQL
            cursor.execute(
                "INSERT INTO conversations (pdf_id, question, answer, timestamp) VALUES (%s, %s, %s, %s)",
                (pdf_id, question, answer, datetime.now())
            )
        else:
            # SQLite
            cursor.execute(
                "INSERT INTO conversations (pdf_id, question, answer, timestamp) VALUES (?, ?, ?, ?)",
                (pdf_id, question, answer, datetime.now())
            )
        conn.commit()


def fetch_conversations(pdf_id):
    """Fetch conversation history for a specific PDF from the database."""
    with get_db_connection() as conn:
        if DATABASE_URL:
            # PostgreSQL
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute(
                "SELECT question, answer, timestamp FROM conversations WHERE pdf_id = %s ORDER BY timestamp",
                (pdf_id,)
            )
            return [dict(row) for row in cursor.fetchall()]
        else:
            # SQLite
            cursor = conn.cursor()
            cursor.execute(
                "SELECT question, answer, timestamp FROM conversations WHERE pdf_id = ? ORDER BY timestamp",
                (pdf_id,)
            )
            return [dict(row) for row in cursor.fetchall()]
