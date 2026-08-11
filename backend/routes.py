from pathlib import Path
from dotenv import load_dotenv
import os

# CRITICAL: Load environment variables BEFORE any other imports to ensure database connectivity
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

from fastapi import APIRouter, File, UploadFile, HTTPException, Depends, Response, Request
from pydantic import BaseModel, EmailStr
from PyPDF2 import PdfReader
import jwt
from datetime import datetime, timedelta
from passlib.context import CryptContext
import google.generativeai as genai
from groq import Groq

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_postgres import PGVector
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from .database import (
    insert_document, get_db_connection, insert_conversation, fetch_conversations,
    create_user, get_user_by_email, fetch_documents
)



router = APIRouter()

@router.get("/debug_db")
async def debug_db():
    """Diagnostic endpoint to verify which database is active."""
    from .database import DATABASE_URL
    if DATABASE_URL:
        return {"status": "Supabase (Active)", "url_preview": f"{DATABASE_URL[:15]}..."}
    else:
        return {"status": "SQLite (Fallback)", "warning": "DATABASE_URL not detected in environment."}

@router.get("/cron")
async def cron_ping():
    return {"status": "ok"}

# Verify API keys and configure clients
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in environment variables")
genai.configure(api_key=GOOGLE_API_KEY)

# Initialize Groq only if key is available, or use a placeholder to avoid crash at startup
if not GROQ_API_KEY:
    print("Warning: GROQ_API_KEY not found. Groq features will be disabled until set.")
    # Initialize with a placeholder to avoid SDK crash; actual calls will still fail but server will start.
    groq_client = Groq(api_key="PASTE_GROQ_KEY_IN_ENV")
else:
    groq_client = Groq(api_key=GROQ_API_KEY)

# Database Connection URL (Ensuring compatibility for PGVector)
# PGVector requires postgresql:// format, some providers give postgres://
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    CONNECTION_STRING = DATABASE_URL.replace("postgres://", "postgresql://", 1)
else:
    CONNECTION_STRING = DATABASE_URL

# Auth Configurations
JWT_SECRET = os.getenv("JWT_SECRET", "very_secret_dev_key_here")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

VECTOR_STORAGE_DIR = Path(__file__).parent / "vector_db"
VECTOR_STORAGE_DIR.mkdir(exist_ok=True)

# In-memory storage for vector stores
vector_stores = {}

# Pydantic Schemas
class UserRegister(BaseModel):
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class QuestionRequest(BaseModel):
    question: str
    pdf_id: str

import bcrypt

# ----------------- AUTHENTICATION HELPERS -----------------
def verify_password(plain_password, hashed_password):
    # Bcrypt cannot handle >72 bytes, so we truncate
    pwd_bytes = plain_password.encode('utf-8')[:72]
    hash_bytes = hashed_password.encode('utf-8')
    try:
        return bcrypt.checkpw(pwd_bytes, hash_bytes)
    except ValueError:
        return False

def get_password_hash(password):
    pwd_bytes = password.encode('utf-8')[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode('utf-8')

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, JWT_SECRET, algorithm=ALGORITHM)

def get_current_user(request: Request):
    """Dependency to get the current authenticated user ID from HTTP-only cookie or Bearer token."""
    token = request.cookies.get("auth_token")
    
    # Fallback to Authorization Header
    auth_header = request.headers.get("Authorization")
    if not token and auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated. missing auth_token cookie or Bearer header.")
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid auth token format.")
            
        # PRODUCTION FIX: Verify the user actually exists in the current database (Supabase)
        # This prevents 'ghost tokens' from previous SQLite sessions from working.
        from .database import get_db_connection, RealDictCursor, DATABASE_URL
        with get_db_connection() as conn:
            if DATABASE_URL:
                cursor = conn.cursor(cursor_factory=RealDictCursor)
                cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
            else:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
            
            if not cursor.fetchone():
                raise HTTPException(status_code=401, detail="User no longer exists in current database. Please re-register.")
                
        return user_id
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Auth token has expired.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials.")

# ----------------- AUTHENTICATION ROUTES -----------------
@router.post("/register/")
async def register_user(user: UserRegister):
    existing_user = get_user_by_email(user.email)
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered.")
    
    # Optional constraint: we can enforce length in backend logic rather than relying fully on DB
    if len(user.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    hashed_password = get_password_hash(user.password)
    try:
        user_id = create_user(user.email, hashed_password)
        return {"message": "User successfully registered. You can now log in.", "user_id": user_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/login/")
async def login_user(response: Response, user: UserLogin):
    db_user = get_user_by_email(user.email)
    if not db_user or not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    
    # Issue Secure JWT Cookie (Kept for cookie support)
    access_token = create_access_token(data={"sub": db_user["id"]})
    
    response.set_cookie(
        key="auth_token",
        value=access_token,
        httponly=True,
        max_age=ACCESS_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        samesite="Lax"
    )
    return {"message": "Login successful", "access_token": access_token}

@router.post("/logout/")
async def logout(response: Response):
    response.delete_cookie("auth_token")
    return {"message": "Logged out successfully"}

@router.get("/me/")
async def get_me(user_id: str = Depends(get_current_user)):
    """A clean endpoint for frontend to check if user is logged in."""
    return {"user_id": user_id}

# ----------------- PDF ENGINES ROUTES -----------------
def get_text_chunks(text):
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=10000, chunk_overlap=1000)
    return text_splitter.split_text(text)

@router.post("/upload_pdf/")
async def upload_pdf(file: UploadFile = File(...), user_id: str = Depends(get_current_user)):
    try:
        text = ""
        pdf_reader = PdfReader(file.file)
        for page in pdf_reader.pages:
            text += page.extract_text()
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="No text extracted from PDF")
        
        # Protect & Link doc to user
        pdf_id = insert_document(user_id, file.filename)
        chunks = get_text_chunks(text)
        
        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            google_api_key=GOOGLE_API_KEY
        )
        
        # PGVECTOR: Store embeddings directly in Supabase
        vector_store = PGVector(
            embeddings=embeddings,
            collection_name=f"pdf_{pdf_id}",
            connection=CONNECTION_STRING,
            use_jsonb=True,
        )
        vector_store.add_texts(chunks)
        
        return {"message": "PDF processed and stored in database", "pdf_id": pdf_id, "chunks_created": len(chunks)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")

@router.post("/ask_question/")
async def ask_question(request: QuestionRequest, user_id: str = Depends(get_current_user)):
    try:
        question = request.question
        pdf_id = request.pdf_id
        
        # Security: In a full prod system, verify the pdf_id actually belongs to the user querying it
        # For now, it inserts conversations linked explicitly to user_id.

        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            google_api_key=GOOGLE_API_KEY
        )
        
        # Load the vector store from Supabase for this specific PDF focus
        vector_store = PGVector(
            embeddings=embeddings,
            collection_name=f"pdf_{pdf_id}",
            connection=CONNECTION_STRING,
            use_jsonb=True,
        )
        
        docs = vector_store.similarity_search(question, k=3)
        
        if not docs:
            return {"answer": "No relevant context found for this question."}
        
        context = "\n\n".join([doc.page_content for doc in docs])
        # Inference using Groq
        chat_completion = groq_client.chat.completions.create(
            messages=[
                {
                    "role": "system",
                    "content": "You are a helpful assistant. Answer the user's question based ONLY on the provided context. If the answer is not in the context, say you don't know."
                },
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {question}"
                }
            ],
            model="llama-3.3-70b-versatile",
        )
        answer = chat_completion.choices[0].message.content
        
        # Save to user-specific chat history
        insert_conversation(user_id, pdf_id, question, answer)
        
        return {"answer": answer, "pdf_id": pdf_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error answering question: {str(e)}")

@router.get("/get_uploaded_pdfs/")
async def get_uploaded_pdfs(user_id: str = Depends(get_current_user)):
    try:
        # Fetch strictly the USER's own PDFs
        docs = fetch_documents(user_id)
        return {
            "pdfs": [{"pdf_id": d["id"], "filename": d["filename"], "upload_date": d["upload_date"]} for d in docs]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching PDFs: {str(e)}")

@router.get("/get_conversation/")
async def get_conversation(pdf_id: str, user_id: str = Depends(get_current_user)):
    """Fetch history securely bound to the user's ID for that specific PDF."""
    try:
        conversations = fetch_conversations(user_id, pdf_id)
        return {"conversation": conversations}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching conversation: {str(e)}")