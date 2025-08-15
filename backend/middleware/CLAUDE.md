# CLAUDE.md - Middleware Module

This file provides guidance to Claude Code (claude.ai/code) when working with the middleware module, which contains FastAPI middleware components for cross-cutting concerns.

## Module Overview

The `backend/middleware/` module contains FastAPI middleware components that handle authentication, error processing, logging, and other cross-cutting concerns that apply to all API requests.

## Middleware Files

### Authentication Middleware (`auth.py`)

Handles JWT token validation and user authentication for API requests.

#### AuthenticationMiddleware Class

FastAPI middleware that processes JWT tokens and sets user context.

**Features:**
- JWT token validation from Authorization header
- User context extraction and storage in request state
- Flexible authentication (optional for some endpoints)
- Support for both Bearer token and direct JWT formats
- Comprehensive error handling for invalid tokens

#### Key Functions

- **`AuthenticationMiddleware.__init__(app, secret_key)`** - Initialize middleware with JWT secret
- **`AuthenticationMiddleware.dispatch(request, call_next)`** - Main middleware processing function
- **`get_current_user(request)`** - Extract authenticated user from request
- **`is_authenticated(request)`** - Check if request has valid authentication
- **`decode_jwt_token(token, secret_key)`** - Decode and validate JWT token

#### Usage Examples

```python
# In main.py
from middleware.auth import AuthenticationMiddleware

# Add to FastAPI app
app.add_middleware(AuthenticationMiddleware)

# In route handlers
from middleware.auth import get_current_user, is_authenticated

@app.get("/protected-endpoint")
async def protected_route(request: Request):
    # Get current user (returns None if not authenticated)
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Use user information
    return {"user_id": current_user.id, "email": current_user.email}

@app.get("/optional-auth-endpoint") 
async def optional_auth_route(request: Request):
    # Check if authenticated
    if is_authenticated(request):
        current_user = get_current_user(request)
        # Personalized response
        return {"message": f"Hello {current_user.email}"}
    else:
        # Anonymous response
        return {"message": "Hello anonymous user"}
```

#### Token Format

The middleware expects JWT tokens in the Authorization header:

```
Authorization: Bearer <jwt_token>
```

Or direct JWT token:

```
Authorization: <jwt_token>
```

#### User Object Structure

The middleware extracts user information into a user object:

```python
class User:
    id: str          # User ID from JWT
    email: str       # User email from JWT
    sub: str         # JWT subject claim
    exp: int         # Token expiration timestamp
    iat: int         # Token issued at timestamp
```

### Error Handler Middleware (`error_handler.py`)

Provides global error handling and structured error responses.

#### ErrorHandlerMiddleware Class

FastAPI middleware that catches and processes all unhandled exceptions.

**Features:**
- Global exception handling for all API endpoints
- Structured error logging with context information
- Consistent error response format
- Error ID generation for tracking
- Development vs production error details
- Performance monitoring integration

#### GlobalErrorHandler Class

Utility class for error capture and processing.

**Key Methods:**
- **`capture_error(exception, context)`** - Capture and log error with context
- **`format_error_response(error_id, message, details)`** - Format standardized error response
- **`generate_error_id()`** - Generate unique error tracking ID

#### Usage Examples

```python
# In main.py
from middleware.error_handler import ErrorHandlerMiddleware

# Add to FastAPI app (should be first middleware)
app.add_middleware(ErrorHandlerMiddleware)

# In application code
from middleware.error_handler import GlobalErrorHandler

def some_processing_function():
    try:
        # Your code here
        risky_operation()
    except Exception as e:
        error_id = GlobalErrorHandler.capture_error(
            e, 
            context={
                "function": "some_processing_function",
                "user_id": "user-123",
                "operation": "risky_operation"
            }
        )
        # Handle error appropriately
        raise ProcessingError(f"Operation failed: {error_id}")
```

#### Error Response Format

All errors are returned in a consistent format:

```json
{
    "error": {
        "id": "error-uuid-12345",
        "message": "User-friendly error message",
        "type": "validation_error",
        "timestamp": "2024-01-15T10:30:00Z",
        "details": {
            "field": "additional context in development mode"
        }
    }
}
```

#### Error Types

The middleware categorizes errors into standard types:

- **`validation_error`** - Input validation failures
- **`authentication_error`** - Authentication/authorization issues
- **`not_found_error`** - Resource not found
- **`external_service_error`** - Third-party service failures
- **`processing_error`** - Internal processing failures
- **`rate_limit_error`** - Rate limiting violations
- **`server_error`** - Unexpected server errors

## Middleware Development Patterns

### Creating New Middleware

1. **Define the middleware class**:

```python
# middleware/my_middleware.py
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from typing import Callable
import logging
import time

logger = logging.getLogger(__name__)

class MyCustomMiddleware(BaseHTTPMiddleware):
    """Custom middleware for handling specific cross-cutting concerns"""
    
    def __init__(self, app, config: dict = None):
        super().__init__(app)
        self.config = config or {}
        self.enabled = self.config.get("enabled", True)
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Main middleware processing"""
        
        if not self.enabled:
            return await call_next(request)
        
        # Pre-processing
        start_time = time.time()
        request_id = self._generate_request_id()
        
        logger.info(f"Processing request {request_id}: {request.method} {request.url}")
        
        try:
            # Add custom headers or modify request
            request.state.request_id = request_id
            request.state.start_time = start_time
            
            # Process request
            response = await call_next(request)
            
            # Post-processing
            processing_time = time.time() - start_time
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Processing-Time"] = str(processing_time)
            
            logger.info(f"Request {request_id} completed in {processing_time:.3f}s")
            return response
            
        except Exception as e:
            logger.error(f"Request {request_id} failed: {e}")
            raise
    
    def _generate_request_id(self) -> str:
        """Generate unique request ID"""
        import uuid
        return str(uuid.uuid4())[:8]
```

2. **Add to FastAPI application**:

```python
# In main.py
from middleware.my_middleware import MyCustomMiddleware

# Add middleware with configuration
app.add_middleware(
    MyCustomMiddleware,
    config={"enabled": True, "custom_option": "value"}
)
```

3. **Test the middleware**:

```python
# tests/unit/middleware/test_my_middleware.py
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from middleware.my_middleware import MyCustomMiddleware

@pytest.fixture
def app():
    app = FastAPI()
    app.add_middleware(MyCustomMiddleware)
    
    @app.get("/test")
    async def test_endpoint():
        return {"message": "test"}
    
    return app

@pytest.fixture
def client(app):
    return TestClient(app)

def test_middleware_adds_headers(client):
    response = client.get("/test")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert "X-Processing-Time" in response.headers
```

### Request/Response Processing Middleware

```python
# middleware/request_processor.py
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import json
import logging

class RequestProcessorMiddleware(BaseHTTPMiddleware):
    """Middleware for processing and logging requests/responses"""
    
    async def dispatch(self, request: Request, call_next):
        # Log incoming request
        await self._log_request(request)
        
        # Process request
        response = await call_next(request)
        
        # Log response
        await self._log_response(request, response)
        
        return response
    
    async def _log_request(self, request: Request):
        """Log incoming request details"""
        logger.info(f"Incoming request: {request.method} {request.url}")
        
        # Log request headers (excluding sensitive ones)
        safe_headers = {
            k: v for k, v in request.headers.items()
            if k.lower() not in ['authorization', 'cookie']
        }
        logger.debug(f"Request headers: {safe_headers}")
        
        # Log request body for POST requests (be careful with size)
        if request.method in ['POST', 'PUT', 'PATCH']:
            try:
                body = await request.body()
                if len(body) < 1000:  # Only log small bodies
                    logger.debug(f"Request body: {body.decode('utf-8')[:500]}")
            except Exception:
                pass  # Ignore body logging errors
    
    async def _log_response(self, request: Request, response: Response):
        """Log response details"""
        logger.info(f"Response: {response.status_code} for {request.method} {request.url}")
```

### Performance Monitoring Middleware

```python
# middleware/performance_monitor.py
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import time
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)

class PerformanceMonitorMiddleware(BaseHTTPMiddleware):
    """Middleware for monitoring API performance"""
    
    def __init__(self, app, slow_request_threshold: float = 1.0):
        super().__init__(app)
        self.slow_request_threshold = slow_request_threshold
        self.metrics: Dict[str, List[float]] = {}
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            processing_time = time.time() - start_time
            endpoint = f"{request.method} {request.url.path}"
            
            # Record metrics
            self._record_metric(endpoint, processing_time)
            
            # Log slow requests
            if processing_time > self.slow_request_threshold:
                logger.warning(
                    f"Slow request: {endpoint} took {processing_time:.3f}s"
                )
            
            # Add performance headers
            response.headers["X-Processing-Time"] = f"{processing_time:.3f}"
            
            return response
            
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"Request failed after {processing_time:.3f}s: {e}")
            raise
    
    def _record_metric(self, endpoint: str, processing_time: float):
        """Record processing time metric"""
        if endpoint not in self.metrics:
            self.metrics[endpoint] = []
        
        self.metrics[endpoint].append(processing_time)
        
        # Keep only last 100 measurements per endpoint
        if len(self.metrics[endpoint]) > 100:
            self.metrics[endpoint] = self.metrics[endpoint][-100:]
    
    def get_metrics_summary(self) -> Dict[str, Dict[str, float]]:
        """Get performance metrics summary"""
        summary = {}
        
        for endpoint, times in self.metrics.items():
            if times:
                summary[endpoint] = {
                    "avg_time": sum(times) / len(times),
                    "min_time": min(times),
                    "max_time": max(times),
                    "request_count": len(times)
                }
        
        return summary
```

## Security Middleware Patterns

### CORS Middleware Configuration

```python
# In main.py
from fastapi.middleware.cors import CORSMiddleware

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"]
)
```

### Rate Limiting Middleware

```python
# middleware/rate_limiter.py
from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import time
from collections import defaultdict, deque
from typing import Dict

class RateLimitingMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware"""
    
    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.request_times: Dict[str, deque] = defaultdict(deque)
    
    async def dispatch(self, request: Request, call_next):
        client_ip = self._get_client_ip(request)
        current_time = time.time()
        
        # Clean old requests (older than 1 minute)
        self._clean_old_requests(client_ip, current_time)
        
        # Check rate limit
        if len(self.request_times[client_ip]) >= self.requests_per_minute:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please try again later."
            )
        
        # Record this request
        self.request_times[client_ip].append(current_time)
        
        return await call_next(request)
    
    def _get_client_ip(self, request: Request) -> str:
        """Get client IP address"""
        # Check for forwarded IP first
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        return str(request.client.host)
    
    def _clean_old_requests(self, client_ip: str, current_time: float):
        """Remove requests older than 1 minute"""
        cutoff_time = current_time - 60  # 60 seconds ago
        
        while (self.request_times[client_ip] and 
               self.request_times[client_ip][0] < cutoff_time):
            self.request_times[client_ip].popleft()
```

## Middleware Integration Best Practices

### Middleware Order

The order of middleware addition is important:

```python
# In main.py
from middleware.error_handler import ErrorHandlerMiddleware
from middleware.auth import AuthenticationMiddleware
from middleware.performance_monitor import PerformanceMonitorMiddleware
from fastapi.middleware.cors import CORSMiddleware

# Add middleware in correct order (reverse of execution order)
app.add_middleware(ErrorHandlerMiddleware)      # Last to execute (catches all errors)
app.add_middleware(AuthenticationMiddleware)    # Process auth after error handling
app.add_middleware(PerformanceMonitorMiddleware) # Monitor performance
app.add_middleware(CORSMiddleware, ...)         # Handle CORS first
```

### Conditional Middleware

```python
# middleware/conditional.py
from config.settings import settings

class ConditionalMiddleware:
    """Apply middleware conditionally based on configuration"""
    
    @staticmethod
    def add_development_middleware(app):
        """Add middleware only in development"""
        if settings.debug:
            app.add_middleware(DetailedLoggingMiddleware)
            app.add_middleware(PerformanceMonitorMiddleware)
    
    @staticmethod
    def add_production_middleware(app):
        """Add middleware only in production"""
        if not settings.debug:
            app.add_middleware(SecurityHeadersMiddleware)
            app.add_middleware(RateLimitingMiddleware)
```

### Testing Middleware

```python
# tests/unit/middleware/test_auth_middleware.py
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from middleware.auth import AuthenticationMiddleware
import jwt

@pytest.fixture
def app():
    app = FastAPI()
    app.add_middleware(AuthenticationMiddleware)
    
    @app.get("/protected")
    async def protected_endpoint(request):
        from middleware.auth import get_current_user
        user = get_current_user(request)
        if not user:
            raise HTTPException(status_code=401)
        return {"user_id": user.id}
    
    return app

@pytest.fixture
def client(app):
    return TestClient(app)

def test_valid_jwt_token(client):
    # Create valid JWT token
    token = jwt.encode(
        {"sub": "user-123", "email": "test@example.com"},
        "test-secret",
        algorithm="HS256"
    )
    
    response = client.get(
        "/protected",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    assert response.json()["user_id"] == "user-123"

def test_invalid_jwt_token(client):
    response = client.get(
        "/protected",
        headers={"Authorization": "Bearer invalid-token"}
    )
    
    assert response.status_code == 401

def test_missing_auth_header(client):
    response = client.get("/protected")
    assert response.status_code == 401
```

## Common Middleware Tasks

### Adding Authentication to New Endpoints

1. Ensure AuthenticationMiddleware is added to the app
2. Use helper functions in route handlers:

```python
@app.get("/my-endpoint")
async def my_endpoint(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Your endpoint logic here
    return {"data": "protected data"}
```

### Adding New Error Types

1. Extend error type mapping in `error_handler.py`
2. Add new exception classes if needed
3. Update error response format if required
4. Test error handling thoroughly

### Customizing Error Responses

1. Modify `format_error_response` in `GlobalErrorHandler`
2. Add environment-specific error details
3. Include relevant context information
4. Maintain consistent error format

### Performance Monitoring Integration

1. Extend `PerformanceMonitorMiddleware` with new metrics
2. Add integration with external monitoring systems
3. Create performance dashboards
4. Set up alerting for performance thresholds

## Best Practices

1. **Order Matters**: Add middleware in the correct order
2. **Error Handling**: Ensure all middleware handles errors gracefully
3. **Performance**: Keep middleware processing lightweight
4. **Security**: Validate and sanitize all inputs in middleware
5. **Logging**: Add appropriate logging for debugging
6. **Testing**: Test middleware thoroughly with various scenarios
7. **Configuration**: Make middleware configurable for different environments
8. **Documentation**: Document middleware behavior and configuration options