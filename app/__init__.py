from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router
from app.middleware import SecurityHeadersMiddleware, RequestLoggingMiddleware

app = FastAPI(
    title="AgentAffiliate",
    version="0.2.0",
    docs_url="/api/docs",      # Move docs away from root
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json"
)

# CORS - restrictive in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://agentaffiliate.io", "https://dashboard.agentaffiliate.io"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "X-API-Key", "Content-Type",
                   "X-Webhook-Signature", "X-Webhook-Timestamp"],
)

# Security headers on every response
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)

app.include_router(api_router, prefix="/api/v1")

@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.2.0"}
