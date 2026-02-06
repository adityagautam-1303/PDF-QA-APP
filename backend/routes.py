from fastapi import APIRouter, File, UploadFile, HTTPException
from pydantic import BaseModel
from PyPDF2 import PdfReader
from dotenv import load_dotenv
import os
import google.generativeai as genai

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from .database import insert_document, get_db_connection, insert_conversation, fetch_conversations

# Load environment variables
load_dotenv()
router = APIRouter()

# Verify API key and configure genai
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in environment variables")

# Configure the Google Generative AI SDK directly
genai.configure(api_key=GOOGLE_API_KEY)

# In-memory storage for vector stores
vector_stores = {}

class QuestionRequest(BaseModel):
    question: str
    pdf_id: str


def get_text_chunks(text):
    """Split text into chunks for processing"""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=10000, 
        chunk_overlap=1000
    )
    chunks = text_splitter.split_text(text)
    return chunks


@router.post("/upload_pdf/")
async def upload_pdf(file: UploadFile = File(...)):
    """Upload and process a PDF file"""
    try:
        # Extract text from PDF
        text = ""
        pdf_reader = PdfReader(file.file)
        for page in pdf_reader.pages:
            text += page.extract_text()
        
        if not text.strip():
            raise HTTPException(status_code=400, detail="No text could be extracted from the PDF")
        
        # Insert document into database
        pdf_id = insert_document(file.filename)
        
        # Split text into chunks
        chunks = get_text_chunks(text)
        
        # Create embeddings
        embeddings = GoogleGenerativeAIEmbeddings(
            model="models/gemini-embedding-001",
            google_api_key=GOOGLE_API_KEY
        )
        
        # Create vector store
        vector_store = FAISS.from_texts(chunks, embedding=embeddings)
        vector_stores[pdf_id] = vector_store
        
        return {
            "message": "PDF uploaded and processed successfully",
            "pdf_id": pdf_id,
            "chunks_created": len(chunks)
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")


@router.post("/ask_question/")
async def ask_question(request: QuestionRequest):
    """Ask a question about an uploaded PDF"""
    try:
        print(f"[DEBUG] Received question request")
        question = request.question
        pdf_id = request.pdf_id
        print(f"[DEBUG] Question: {question}")
        print(f"[DEBUG] PDF ID: {pdf_id}")
        
        # Check if PDF exists
        if pdf_id not in vector_stores:
            print(f"[ERROR] PDF not found: {pdf_id}")
            print(f"[DEBUG] Available PDFs: {list(vector_stores.keys())}")
            raise HTTPException(status_code=404, detail="PDF not found. Please upload the PDF first.")
        
        print(f"[DEBUG] PDF found, retrieving vector store")
        # Get vector store
        vector_store = vector_stores[pdf_id]
        
        print(f"[DEBUG] Searching for similar documents")
        # Retrieve relevant documents
        docs = vector_store.similarity_search(question, k=3)
        
        if not docs:
            print(f"[DEBUG] No documents found")
            return {"answer": "No relevant context found for this question."}
        
        print(f"[DEBUG] Found {len(docs)} documents")
        # Format context from retrieved documents
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # Create prompt
        prompt = f"""Answer the question as detailed as possible from the provided context. 
If the answer is not available in the context, say "The answer is not available in the provided context."

Context:
{context}

Question: 
{question}

Answer:"""
        
        print(f"[DEBUG] Calling Gemini API")
        
        # Use the available Gemini 2.5 Flash model
        model_name = 'models/gemini-2.5-flash'
        print(f"[DEBUG] Using model: {model_name}")
        
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt)
        answer = response.text
        print(f"[DEBUG] Success! Got response from Gemini")
        print(f"[DEBUG] Got response from Gemini")
        
        print(f"[DEBUG] Saving to database")
        # Save conversation to database
        insert_conversation(pdf_id, question, answer)
        
        print(f"[DEBUG] Returning answer")
        return {
            "answer": answer,
            "pdf_id": pdf_id
        }
    
    except HTTPException as he:
        print(f"[ERROR] HTTPException: {he.detail}")
        raise
    except Exception as e:
        print(f"[ERROR] Exception: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error processing question: {str(e)}")


@router.get("/get_uploaded_pdfs/")
async def get_uploaded_pdfs():
    """Get list of all uploaded PDFs"""
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT id, filename, upload_date FROM documents")
        rows = cursor.fetchall()
        cursor.close()
        connection.close()
        
        return {
            "pdfs": [
                {
                    "pdf_id": row["id"], 
                    "filename": row["filename"], 
                    "upload_date": row["upload_date"]
                }
                for row in rows
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching PDFs: {str(e)}")


@router.get("/get_conversation/")
async def get_conversation(pdf_id: str):
    """Get conversation history for a specific PDF"""
    try:
        conversations = fetch_conversations(pdf_id)
        return {"conversation": conversations}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching conversation: {str(e)}")