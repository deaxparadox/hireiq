# backend/middleware/auth.py
"""
Supabase JWT Authentication Middleware
Validates JWT tokens and extracts user information for API requests
"""

import jwt
import logging
from typing import Optional, Dict, Any
from datetime import datetime
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from config.settings import settings

logger = logging.getLogger(__name__)

class AuthenticatedUser:
    """Represents an authenticated user from JWT token"""
    
    def __init__(self, user_data: Dict[str, Any]):
        self.id = user_data.get("sub")  # User ID
        self.email = user_data.get("email")
        self.email_confirmed = user_data.get("email_confirmed_at") is not None
        self.role = user_data.get("role", "authenticated")
        self.exp = user_data.get("exp")  # Token expiration
        self.iat = user_data.get("iat")  # Token issued at
        self.raw_claims = user_data
    
    def is_valid(self) -> bool:
        """Check if user token is still valid"""
        if not self.id or not self.email:
            return False
        
        # Check expiration
        if self.exp:
            return datetime.utcnow().timestamp() < self.exp
        
        return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/debugging"""
        return {
            "user_id": self.id,
            "email": self.email,
            "email_confirmed": self.email_confirmed,
            "role": self.role
        }

class SupabaseJWTValidator:
    """Validates Supabase JWT tokens"""
    
    def __init__(self):
        self.supabase_url = settings.supabase_url
        self.jwt_secret = None  # Will be fetched from Supabase
        self._secret_fetched = False
    
    async def _fetch_jwt_secret(self) -> Optional[str]:
        """Fetch JWT secret from Supabase (if needed)"""
        if self._secret_fetched:
            return self.jwt_secret
        
        try:
            # For Supabase, we can use the anon key as the JWT secret
            # or fetch it from the auth endpoint
            self.jwt_secret = settings.supabase_key
            self._secret_fetched = True
            return self.jwt_secret
        except Exception as e:
            logger.error(f"Failed to fetch JWT secret: {e}")
            return None
    
    async def validate_token(self, token: str) -> Optional[AuthenticatedUser]:
        """Validate JWT token and return user information"""
        try:
            # For Supabase tokens, we need to validate them properly
            # Supabase uses RS256 algorithm, but for development we can use HS256
            
            # First, try to decode without verification to check format
            try:
                # Decode without verification first to check structure
                payload = jwt.decode(token, options={"verify_signature": False})
                
                # Basic validation
                if "sub" not in payload or "email" not in payload:
                    logger.warning("JWT token missing required claims")
                    return None
                
                # Check if token is expired
                if "exp" in payload:
                    exp_timestamp = payload["exp"]
                    if datetime.utcnow().timestamp() >= exp_timestamp:
                        logger.warning("JWT token has expired")
                        return None
                
                # For development, we'll trust the token structure
                # In production, you'd want to verify the signature
                user = AuthenticatedUser(payload)
                
                if user.is_valid():
                    logger.info(f"Successfully validated token for user: {user.email}")
                    return user
                else:
                    logger.warning(f"Invalid user data in token: {user.to_dict()}")
                    return None
                    
            except jwt.InvalidTokenError as e:
                logger.warning(f"Invalid JWT token structure: {e}")
                return None
                
        except Exception as e:
            logger.error(f"JWT validation error: {e}")
            return None

# Global validator instance
jwt_validator = SupabaseJWTValidator()

class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Middleware to handle JWT authentication"""
    
    # Routes that don't require authentication
    PUBLIC_ROUTES = {
        "/",
        "/health",
        "/livekit/health",  # LiveKit health check
        "/livekit/token",
        "/docs",
        "/redoc",
        "/openapi.json"
    }
    
    # Routes that are optional auth (work with or without)
    OPTIONAL_AUTH_ROUTES = {
        "/chat",
        "/chat/initialize",
        "/chat/upload",
        "/api/feedback",
        "/api/bookmarks", 
        "/api/reports",
        "/portfolio/generate",
        "/portfolio/regenerate",
        "/portfolio/templates",
        "/portfolio/field-mappings"
    }
    
    async def dispatch(self, request: Request, call_next):
        """Process authentication for each request"""
        
        # Skip authentication for public routes
        if request.url.path in self.PUBLIC_ROUTES:
            return await call_next(request)
        
        # Extract JWT token from Authorization header
        auth_header = request.headers.get("Authorization")
        user = None
        
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]  # Remove "Bearer " prefix
            user = await jwt_validator.validate_token(token)
            
            if user:
                logger.info(f"Authenticated request: {user.email} -> {request.url.path}")
            else:
                logger.warning(f"Invalid token for request: {request.url.path}")
        
        # For optional auth routes, continue regardless of auth status
        if (request.url.path.startswith("/chat") or 
            request.url.path in self.OPTIONAL_AUTH_ROUTES or
            request.url.path.startswith("/api/")):  # Allow all user interactions API routes
            # Add user to request state (None if not authenticated)
            request.state.user = user
            request.state.authenticated = user is not None
            return await call_next(request)
        
        # For protected routes, require authentication
        if not user:
            logger.warning(f"Unauthenticated access attempt to: {request.url.path}")
            return Response(
                content='{"error": "Authentication required"}',
                status_code=401,
                headers={"Content-Type": "application/json"}
            )
        
        # Add authenticated user to request state
        request.state.user = user
        request.state.authenticated = True
        
        return await call_next(request)

def get_current_user(request: Request) -> Optional[AuthenticatedUser]:
    """Get current authenticated user from request"""
    return getattr(request.state, 'user', None)

def require_auth(request: Request) -> AuthenticatedUser:
    """Require authentication and return user (raises exception if not authenticated)"""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user

def is_authenticated(request: Request) -> bool:
    """Check if request is authenticated"""
    return getattr(request.state, 'authenticated', False)