"""
Security middleware: headers hardening + request logging.
"""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import time, logging

logger = logging.getLogger("agentaffiliate.security")

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        return response

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration = time.time() - start
        client_ip = request.headers.get("X-Forwarded-For",
                     request.client.host if request.client else "unknown")
        logger.info(f"{request.method} {request.url.path} status={response.status_code} "
                     f"duration={duration:.3f}s ip={client_ip}")
        if duration > 10:
            logger.warning(f"SLOW REQUEST: {request.url.path} took {duration:.1f}s from {client_ip}")
        return response
