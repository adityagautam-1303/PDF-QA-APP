from fastapi import FastAPI
from backend.routes_demo import router as api_router  
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Setting up CORS middleware for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for demo
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
