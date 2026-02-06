from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
import os
import google.generativeai as genai

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_google_genai import GoogleGenerativeAIEmbeddings

# Load environment variables
load_dotenv()
router = APIRouter()

# Verify API key and configure genai
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in environment variables")

genai.configure(api_key=GOOGLE_API_KEY)

# DUMMY DATA - Sample documents
SAMPLE_DOCUMENTS = {
    "doc1": {
        "title": "Python Programming Guide",
        "content": """
        Python is a high-level, interpreted programming language known for its simplicity and readability.
        
        Key Features:
        - Easy to learn and use
        - Extensive standard library
        - Supports multiple programming paradigms (OOP, functional, procedural)
        - Great for web development, data science, automation, and AI
        
        Popular Python Frameworks:
        - Django and Flask for web development
        - NumPy and Pandas for data analysis
        - TensorFlow and PyTorch for machine learning
        
        Python uses indentation to define code blocks, making it very readable.
        Variables are dynamically typed, meaning you don't need to declare their type.
        """
    },
    "doc2": {
        "title": "Machine Learning Basics",
        "content": """
        Machine Learning is a subset of artificial intelligence that enables systems to learn from data.
        
        Types of Machine Learning:
        1. Supervised Learning - Learning from labeled data (e.g., classification, regression)
        2. Unsupervised Learning - Finding patterns in unlabeled data (e.g., clustering)
        3. Reinforcement Learning - Learning through trial and error with rewards
        
        Common Algorithms:
        - Linear Regression
        - Decision Trees
        - Neural Networks
        - Support Vector Machines
        - K-Means Clustering
        
        Applications:
        - Image recognition
        - Natural language processing
        - Recommendation systems
        - Fraud detection
        - Autonomous vehicles
        """
    },
    "doc3": {
        "title": "Web Development Guide",
        "content": """
        Web development involves creating websites and web applications.
        
        Frontend Technologies:
        - HTML: Structure of web pages
        - CSS: Styling and layout
        - JavaScript: Interactivity and dynamic content
        - React, Vue, Angular: Modern JavaScript frameworks
        
        Backend Technologies:
        - Node.js, Python (Django/Flask), Ruby on Rails
        - Databases: PostgreSQL, MongoDB, MySQL
        - APIs: RESTful, GraphQL
        
        Key Concepts:
        - Responsive design for mobile devices
        - Client-server architecture
        - HTTP protocols and methods (GET, POST, PUT, DELETE)
        - Authentication and authorization
        - Deployment and hosting
        """
    }
}

# Initialize vector store with dummy data
vector_stores = {}

def init_dummy_data():
    """Initialize vector stores with dummy documents"""
    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/gemini-embedding-001",
        google_api_key=GOOGLE_API_KEY
    )
    
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    
    for doc_id, doc_data in SAMPLE_DOCUMENTS.items():
        # Combine title and content
        full_text = f"{doc_data['title']}\n\n{doc_data['content']}"
        chunks = text_splitter.split_text(full_text)
        
        # Create vector store
        vector_store = FAISS.from_texts(chunks, embedding=embeddings)
        vector_stores[doc_id] = {
            "title": doc_data["title"],
            "vector_store": vector_store
        }

# Initialize on startup
print("[INFO] Initializing dummy data...")
init_dummy_data()
print("[INFO] Dummy data loaded successfully!")


class QuestionRequest(BaseModel):
    question: str
    doc_id: str = "doc1"  # Default to first document


@router.get("/get_documents/")
async def get_documents():
    """Get list of available sample documents with content"""
    return {
        "documents": [
            {
                "id": doc_id, 
                "title": SAMPLE_DOCUMENTS[doc_id]["title"],
                "content": SAMPLE_DOCUMENTS[doc_id]["content"].strip()
            }
            for doc_id in SAMPLE_DOCUMENTS.keys()
        ]
    }


@router.post("/ask_question/")
async def ask_question(request: QuestionRequest):
    """Ask a question about a sample document"""
    try:
        question = request.question
        doc_id = request.doc_id
        
        print(f"[DEBUG] Question: {question}")
        print(f"[DEBUG] Document ID: {doc_id}")
        
        # Check if document exists
        if doc_id not in vector_stores:
            raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")
        
        # Get vector store
        vector_store = vector_stores[doc_id]["vector_store"]
        
        # Search for relevant content
        docs = vector_store.similarity_search(question, k=2)
        
        if not docs:
            return {"answer": "No relevant information found for this question."}
        
        # Format context
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # Create prompt
        prompt = f"""Answer the question based on the provided context.
If the answer is not in the context, say "I don't have information about that in this document."

Context:
{context}

Question: {question}

Answer:"""
        
        print(f"[DEBUG] Calling Gemini API")
        
        # Call Gemini
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        response = model.generate_content(prompt)
        answer = response.text
        
        print(f"[DEBUG] Got response")
        
        return {
            "answer": answer,
            "document": vector_stores[doc_id]["title"]
        }
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
