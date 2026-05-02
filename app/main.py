"""
Main entry point for AgentAffiliate.
Run with: uvicorn app.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.v1.router import api_router
from app.middleware import SecurityHeadersMiddleware, RequestLoggingMiddleware
import os

app = FastAPI(
    title="AgentAffiliate",
    description="The Agentic Economy Platform — Secure affiliate management for autonomous AI agents.",
    version="0.2.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ─── CORS ───
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:8080,http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "X-API-Key", "Content-Type",
                   "X-Webhook-Signature", "X-Webhook-Timestamp"],
)

# ─── Security ───
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)

# ─── API Routes ───
app.include_router(api_router, prefix="/api/v1")

# ─── Static Files (Dashboard) ───
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.isdir(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.2.0"}
