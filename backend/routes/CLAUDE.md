# CLAUDE.md - Routes Module

This file provides guidance to Claude Code (claude.ai/code) when working with the routes module, which contains FastAPI router definitions for organizing API endpoints.

## Module Overview

The `backend/routes/` module contains FastAPI routers that group related API endpoints together. This modular approach helps organize the API structure and makes it easier to manage different functional areas of the application.

## Route Files

### Portfolio Routes (`portfolio_routes.py`)

Handles portfolio-related API endpoints including generation, retrieval, and management.

#### Router Configuration

```python
from fastapi import APIRouter, Request, HTTPException
from models.portfolio_schemas import Portfolio, PortfolioGenerationRequest
from services.portfolio_service import PortfolioGeneratorService

router = APIRouter(
    prefix="/portfolio",
    tags=["portfolio"],
    responses={404: {"description": "Not found"}}
)
```

#### Key Endpoints

**Generate Portfolio**
- **`POST /portfolio/generate`** - Generate new user portfolio
- **Request**: `PortfolioGenerationRequest` model
- **Response**: Generated `Portfolio` model
- **Authentication**: Required

**Get User Portfolio**
- **`GET /portfolio/{user_id}`** - Get existing user portfolio
- **Parameters**: `user_id` (path parameter)
- **Response**: `Portfolio` model or 404
- **Authentication**: Required (must own portfolio)

**Update Portfolio**
- **`PUT /portfolio/{portfolio_id}`** - Update existing portfolio
- **Parameters**: `portfolio_id` (path parameter)
- **Request**: Partial portfolio update data
- **Response**: Updated `Portfolio` model
- **Authentication**: Required (must own portfolio)

**List User Portfolios**
- **`GET /portfolio/user/{user_id}/list`** - List all portfolios for user
- **Parameters**: `user_id` (path parameter), optional query parameters for filtering
- **Response**: List of `Portfolio` models
- **Authentication**: Required (must be owner or admin)

#### Usage Examples

```python
from routes.portfolio_routes import router
from main import app

# Include router in main application
app.include_router(router)

# Example endpoint implementation
@router.post("/generate")
async def generate_portfolio(
    request: PortfolioGenerationRequest,
    http_request: Request
) -> Portfolio:
    """Generate new user portfolio"""
    
    # Get current user from request
    current_user = get_current_user(http_request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Initialize portfolio service
    portfolio_service = PortfolioGeneratorService()
    
    try:
        # Generate portfolio
        portfolio = await portfolio_service.generate_portfolio(
            profile=request.profile_data,
            template_type=request.template_type
        )
        
        # Set ownership
        portfolio.user_id = current_user.id
        
        # Save to database (if needed)
        # await save_portfolio_to_database(portfolio)
        
        return portfolio
        
    except Exception as e:
        logger.error(f"Portfolio generation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail="Portfolio generation failed"
        )
```

## Router Development Patterns

### Creating New Route Files

1. **Create the router file**:

```python
# routes/my_new_routes.py
from fastapi import APIRouter, Request, HTTPException, Depends
from typing import List, Optional
import logging

from models.my_models import MyModel, MyRequest, MyResponse
from services.my_service import MyService
from middleware.auth import get_current_user, is_authenticated

logger = logging.getLogger(__name__)

# Create router with configuration
router = APIRouter(
    prefix="/my-feature",
    tags=["my-feature"],
    dependencies=[],  # Global dependencies for all routes
    responses={
        404: {"description": "Resource not found"},
        422: {"description": "Validation error"},
        500: {"description": "Internal server error"}
    }
)

@router.get("/", response_model=List[MyResponse])
async def list_resources(
    request: Request,
    limit: int = 10,
    offset: int = 0,
    filter_param: Optional[str] = None
) -> List[MyResponse]:
    """List resources with pagination and filtering"""
    
    current_user = get_current_user(request)
    
    try:
        logger.info(f"Listing resources: limit={limit}, offset={offset}")
        
        service = MyService()
        resources = await service.list_resources(
            user_id=current_user.id if current_user else None,
            limit=limit,
            offset=offset,
            filter_param=filter_param
        )
        
        logger.info(f"Found {len(resources)} resources")
        return resources
        
    except Exception as e:
        logger.error(f"Failed to list resources: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve resources")

@router.post("/", response_model=MyResponse, status_code=201)
async def create_resource(
    request: MyRequest,
    http_request: Request
) -> MyResponse:
    """Create new resource"""
    
    current_user = get_current_user(http_request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        logger.info(f"Creating resource for user {current_user.id}")
        
        service = MyService()
        resource = await service.create_resource(
            user_id=current_user.id,
            request_data=request
        )
        
        logger.info(f"Created resource with ID {resource.id}")
        return resource
        
    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create resource: {e}")
        raise HTTPException(status_code=500, detail="Failed to create resource")

@router.get("/{resource_id}", response_model=MyResponse)
async def get_resource(
    resource_id: str,
    request: Request
) -> MyResponse:
    """Get specific resource by ID"""
    
    current_user = get_current_user(request)
    
    try:
        logger.info(f"Getting resource {resource_id}")
        
        service = MyService()
        resource = await service.get_resource(
            resource_id=resource_id,
            user_id=current_user.id if current_user else None
        )
        
        if not resource:
            raise HTTPException(status_code=404, detail="Resource not found")
        
        # Check ownership if authentication required
        if hasattr(resource, 'user_id') and current_user:
            if resource.user_id != current_user.id:
                raise HTTPException(status_code=403, detail="Access denied")
        
        return resource
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get resource {resource_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve resource")

@router.put("/{resource_id}", response_model=MyResponse)
async def update_resource(
    resource_id: str,
    request: MyRequest,
    http_request: Request
) -> MyResponse:
    """Update existing resource"""
    
    current_user = get_current_user(http_request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        logger.info(f"Updating resource {resource_id}")
        
        service = MyService()
        
        # Check if resource exists and user owns it
        existing_resource = await service.get_resource(resource_id, current_user.id)
        if not existing_resource:
            raise HTTPException(status_code=404, detail="Resource not found")
        
        if existing_resource.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Update resource
        updated_resource = await service.update_resource(
            resource_id=resource_id,
            request_data=request,
            user_id=current_user.id
        )
        
        logger.info(f"Updated resource {resource_id}")
        return updated_resource
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update resource {resource_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update resource")

@router.delete("/{resource_id}", status_code=204)
async def delete_resource(
    resource_id: str,
    request: Request
):
    """Delete resource"""
    
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        logger.info(f"Deleting resource {resource_id}")
        
        service = MyService()
        
        # Check if resource exists and user owns it
        existing_resource = await service.get_resource(resource_id, current_user.id)
        if not existing_resource:
            raise HTTPException(status_code=404, detail="Resource not found")
        
        if existing_resource.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Delete resource
        await service.delete_resource(resource_id, current_user.id)
        
        logger.info(f"Deleted resource {resource_id}")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete resource {resource_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete resource")
```

2. **Include router in main application**:

```python
# In main.py
from routes.my_new_routes import router as my_routes

app.include_router(my_routes)
```

### Advanced Route Patterns

#### Dependency Injection

```python
# routes/advanced_routes.py
from fastapi import Depends, HTTPException
from typing import Optional

# Dependency functions
async def get_service() -> MyService:
    """Dependency to get service instance"""
    return MyService()

async def get_authenticated_user(request: Request) -> User:
    """Dependency to get authenticated user (required)"""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user

async def get_optional_user(request: Request) -> Optional[User]:
    """Dependency to get user if authenticated"""
    return get_current_user(request)

# Use dependencies in routes
@router.get("/with-dependencies")
async def route_with_dependencies(
    current_user: User = Depends(get_authenticated_user),
    service: MyService = Depends(get_service)
):
    """Route using dependency injection"""
    return await service.do_something(current_user.id)
```

#### Path and Query Parameters

```python
# routes/parameter_examples.py
from fastapi import Query, Path
from typing import Optional, List
from enum import Enum

class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"

@router.get("/search")
async def search_resources(
    # Query parameters
    query: str = Query(..., min_length=1, max_length=100, description="Search query"),
    category: Optional[str] = Query(None, description="Filter by category"),
    tags: List[str] = Query([], description="Filter by tags"),
    limit: int = Query(10, ge=1, le=100, description="Number of results"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    sort_by: str = Query("created_at", description="Sort field"),
    sort_order: SortOrder = Query(SortOrder.DESC, description="Sort order")
):
    """Search resources with advanced filtering"""
    # Implementation here
    pass

@router.get("/{resource_id}/items/{item_id}")
async def get_resource_item(
    # Path parameters with validation
    resource_id: str = Path(..., min_length=1, description="Resource ID"),
    item_id: int = Path(..., gt=0, description="Item ID"),
    # Query parameters
    include_details: bool = Query(False, description="Include detailed information")
):
    """Get specific item from resource"""
    # Implementation here
    pass
```

#### Request/Response Models

```python
# routes/model_examples.py
from models.request_models import CreateRequest, UpdateRequest, SearchRequest
from models.response_models import ResourceResponse, ListResponse, ErrorResponse

@router.post("/", response_model=ResourceResponse)
async def create_with_model(request: CreateRequest) -> ResourceResponse:
    """Create resource with typed request/response"""
    # Pydantic automatically validates request
    # Response model ensures consistent output format
    pass

@router.get("/search", response_model=ListResponse[ResourceResponse])
async def search_with_model(
    search_params: SearchRequest = Depends()
) -> ListResponse[ResourceResponse]:
    """Search with complex request model"""
    # SearchRequest can be used as dependency for query params
    pass

# Custom responses for different status codes
@router.post(
    "/",
    responses={
        201: {"model": ResourceResponse, "description": "Resource created"},
        400: {"model": ErrorResponse, "description": "Bad request"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        422: {"model": ErrorResponse, "description": "Validation error"}
    }
)
async def create_with_custom_responses(request: CreateRequest):
    """Endpoint with custom response documentation"""
    pass
```

#### Middleware Integration

```python
# routes/middleware_integration.py
from middleware.auth import get_current_user
from middleware.error_handler import capture_error

@router.get("/protected")
async def protected_endpoint(request: Request):
    """Endpoint using authentication middleware"""
    
    # Get user from middleware
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401)
    
    # Use error handler for consistent error handling
    try:
        result = await some_risky_operation()
        return result
    except Exception as e:
        error_id = capture_error(e, context={"user_id": current_user.id})
        raise HTTPException(status_code=500, detail=f"Operation failed: {error_id}")
```

## Route Testing

### Unit Testing Routes

```python
# tests/unit/routes/test_my_routes.py
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from main import app
from models.my_models import MyModel

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def mock_service():
    with patch('routes.my_new_routes.MyService') as mock:
        service_instance = AsyncMock()
        mock.return_value = service_instance
        yield service_instance

@pytest.fixture
def auth_headers():
    # Mock JWT token for authenticated requests
    return {"Authorization": "Bearer mock-jwt-token"}

def test_list_resources_unauthenticated(client, mock_service):
    """Test listing resources without authentication"""
    mock_service.list_resources.return_value = []
    
    response = client.get("/my-feature/")
    
    assert response.status_code == 200
    assert response.json() == []
    mock_service.list_resources.assert_called_once()

def test_list_resources_authenticated(client, mock_service, auth_headers):
    """Test listing resources with authentication"""
    mock_resources = [{"id": "1", "name": "Test Resource"}]
    mock_service.list_resources.return_value = mock_resources
    
    response = client.get("/my-feature/", headers=auth_headers)
    
    assert response.status_code == 200
    assert response.json() == mock_resources

def test_create_resource_success(client, mock_service, auth_headers):
    """Test successful resource creation"""
    request_data = {"name": "New Resource", "description": "Test"}
    mock_resource = {"id": "new-123", **request_data}
    mock_service.create_resource.return_value = mock_resource
    
    response = client.post("/my-feature/", json=request_data, headers=auth_headers)
    
    assert response.status_code == 201
    assert response.json() == mock_resource

def test_create_resource_validation_error(client, auth_headers):
    """Test resource creation with invalid data"""
    invalid_data = {"name": ""}  # Empty name should fail validation
    
    response = client.post("/my-feature/", json=invalid_data, headers=auth_headers)
    
    assert response.status_code == 422
    assert "validation" in response.json()["detail"][0]["type"]

def test_get_resource_not_found(client, mock_service):
    """Test getting non-existent resource"""
    mock_service.get_resource.return_value = None
    
    response = client.get("/my-feature/nonexistent")
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

def test_create_resource_unauthorized(client):
    """Test creating resource without authentication"""
    request_data = {"name": "New Resource"}
    
    response = client.post("/my-feature/", json=request_data)
    
    assert response.status_code == 401
```

### Integration Testing Routes

```python
# tests/integration/routes/test_route_integration.py
import pytest
from fastapi.testclient import TestClient
from main import app

@pytest.fixture
def client():
    return TestClient(app)

@pytest.mark.asyncio
async def test_full_resource_lifecycle(client):
    """Test complete resource lifecycle"""
    
    # Create resource
    create_data = {"name": "Integration Test Resource"}
    create_response = client.post("/my-feature/", json=create_data, headers=auth_headers)
    assert create_response.status_code == 201
    
    resource_id = create_response.json()["id"]
    
    # Get resource
    get_response = client.get(f"/my-feature/{resource_id}")
    assert get_response.status_code == 200
    assert get_response.json()["name"] == create_data["name"]
    
    # Update resource
    update_data = {"name": "Updated Resource"}
    update_response = client.put(f"/my-feature/{resource_id}", json=update_data, headers=auth_headers)
    assert update_response.status_code == 200
    assert update_response.json()["name"] == update_data["name"]
    
    # Delete resource
    delete_response = client.delete(f"/my-feature/{resource_id}", headers=auth_headers)
    assert delete_response.status_code == 204
    
    # Verify deletion
    get_deleted_response = client.get(f"/my-feature/{resource_id}")
    assert get_deleted_response.status_code == 404
```

## Router Organization Best Practices

### Grouping Related Endpoints

```python
# Group by feature/domain
routes/
├── auth_routes.py          # Authentication endpoints
├── user_routes.py          # User management
├── portfolio_routes.py     # Portfolio features
├── company_routes.py       # Company data
├── search_routes.py        # Search functionality
└── admin_routes.py         # Administrative endpoints
```

### Router Configuration Standards

```python
# Standard router configuration
router = APIRouter(
    prefix="/feature-name",           # URL prefix
    tags=["feature-name"],           # OpenAPI tags
    dependencies=[],                 # Global dependencies
    responses={                      # Common responses
        404: {"description": "Not found"},
        422: {"description": "Validation error"},
        500: {"description": "Internal server error"}
    }
)
```

### Error Handling Patterns

```python
# Consistent error handling
@router.get("/endpoint")
async def my_endpoint():
    try:
        result = await some_operation()
        return result
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail="Access denied")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
```

## Best Practices

1. **Organization**: Group related endpoints in separate router files
2. **Authentication**: Use consistent authentication patterns across routes
3. **Validation**: Leverage Pydantic models for request/response validation
4. **Error Handling**: Provide consistent error responses and logging
5. **Documentation**: Use clear docstrings and response model definitions
6. **Testing**: Write comprehensive tests for all route scenarios
7. **Dependencies**: Use FastAPI dependency injection for common functionality
8. **Security**: Implement proper authorization checks for protected resources
9. **Performance**: Consider pagination for large result sets
10. **Monitoring**: Add appropriate logging for debugging and monitoring

## Common Route Tasks

### Adding Authentication to Routes

1. Import authentication utilities from middleware
2. Use dependency injection or manual checks in route handlers
3. Implement consistent error responses for unauthorized access
4. Test both authenticated and unauthenticated scenarios

### Implementing CRUD Operations

1. Follow RESTful conventions for URL patterns
2. Use appropriate HTTP methods and status codes
3. Implement proper validation and error handling
4. Add ownership checks for user-specific resources

### Adding Route Documentation

1. Use clear, descriptive docstrings for endpoints
2. Define response models for different status codes
3. Add parameter descriptions and constraints
4. Include example requests and responses in documentation