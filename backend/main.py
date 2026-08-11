from fastapi import FastAPI
from backend.routes import router as api_router  
from fastapi.middleware.cors import CORSMiddleware
import os

app = FastAPI()

# Environment specific configuration
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

# Setting up CORS middleware
# Using regex to allow any origin while still supporting cookies/credentials
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Note: In production, it's safer to list specific domains, but for now we've added common dev/prod ports.


app.include_router(api_router)
