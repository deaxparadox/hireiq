# CLAUDE.md - Models Module

This file provides guidance to Claude Code (claude.ai/code) when working with the models module, which contains data models, schemas, and type definitions.

## Module Overview

The `backend/models/` module contains Pydantic models and data schemas that define the structure of data used throughout the application. These models provide type safety, validation, and serialization for API requests, responses, and internal data structures.

## Model Files

### Profile Models (`profile.py`)

Defines data models for user profiles and conversation management.

#### Core Models

**ChatMessage Model**
```python
class ChatMessage(BaseModel):
    content: str           # User message content
    session_id: str        # Conversation session identifier
    timestamp: Optional[datetime] = None  # Message timestamp
```

**ChatResponse Model**
```python
class ChatResponse(BaseModel):
    message: str                          # Bot response message
    extracted_fields: Dict[str, Any]      # Extracted entities from user input
    profile_completion: Dict[str, Any]    # Profile completeness information
    show_value: bool = False              # Whether to show extraction details
    session_id: str                       # Session identifier
    pending_suggestions: List[Dict] = []  # Profile update suggestions
    panel_data: Optional[Dict] = None     # Company panel display data
    raw_extraction: Optional[Dict] = None # Debug information (debug mode only)
```

**UserProfile Model**
```python
class UserProfile(BaseModel):
    # Basic Information
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    
    # Professional Information
    current_role: Optional[str] = None
    target_role: Optional[str] = None
    target_industry: Optional[str] = None
    career_goal: Optional[str] = None
    years_experience: Optional[int] = None
    
    # Skills and Education
    skills: List[str] = []
    education_level: Optional[str] = None
    certifications: List[str] = []
    languages: List[str] = []
    
    # Preferences
    work_preferences: List[str] = []
    target_company_type: Optional[str] = None
    salary_expectation: Optional[str] = None
    
    # Portfolio and Links
    portfolio_links: List[str] = []
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    
    # Metadata
    profile_completion_score: float = 0.0
    last_updated: Optional[datetime] = None
    created_at: Optional[datetime] = None
    
    class Config:
        extra = "forbid"  # Prevent additional fields
        validate_assignment = True  # Validate on assignment
```

#### Usage Examples

```python
from models.profile import ChatMessage, ChatResponse, UserProfile

# Create chat message
message = ChatMessage(
    content="Show me fintech companies in San Francisco",
    session_id="conv-12345"
)

# Create chat response
response = ChatResponse(
    message="Here are some fintech companies in San Francisco...",
    extracted_fields={"target_industry": "fintech", "location": "San Francisco"},
    profile_completion={},
    session_id="conv-12345",
    pending_suggestions=[
        {
            "field": "target_industry", 
            "suggested_value": "Financial Technology",
            "confidence": 0.9
        }
    ]
)

# Create user profile
profile = UserProfile(
    name="John Doe",
    email="john@example.com",
    current_role="Software Engineer",
    target_role="Senior Software Engineer",
    target_industry="Technology",
    skills=["Python", "JavaScript", "React"],
    years_experience=3,
    location="San Francisco"
)

# Validate and serialize
profile_dict = profile.dict()
profile_json = profile.json()
```

### Portfolio Schemas (`portfolio_schemas.py`)

Defines models for portfolio generation and display.

#### Portfolio Models

**PortfolioSection Model**
```python
class PortfolioSection(BaseModel):
    title: str                    # Section title (e.g., "Skills", "Experience")
    content: str                  # Section content/description
    type: str                     # Section type (skills, experience, projects, etc.)
    order: int                    # Display order
    metadata: Dict[str, Any] = {} # Additional section metadata
```

**Portfolio Model**
```python
class Portfolio(BaseModel):
    user_id: str                          # Owner user ID
    template_type: str                    # Template type (engineer, manager, designer)
    sections: List[PortfolioSection]      # Portfolio sections
    generated_at: datetime                # Generation timestamp
    version: str = "1.0"                  # Portfolio version
    metadata: Dict[str, Any] = {}         # Additional portfolio metadata
    
    class Config:
        extra = "allow"  # Allow additional fields for flexibility
```

**PortfolioGenerationRequest Model**
```python
class PortfolioGenerationRequest(BaseModel):
    profile_data: UserProfile         # User profile data
    template_type: str                # Requested template type
    sections: List[str] = []          # Specific sections to generate
    customization: Dict[str, Any] = {} # Customization options
```

#### Usage Examples

```python
from models.portfolio_schemas import Portfolio, PortfolioSection, PortfolioGenerationRequest

# Create portfolio sections
skills_section = PortfolioSection(
    title="Technical Skills",
    content="Python, JavaScript, React, Node.js, PostgreSQL",
    type="skills",
    order=1,
    metadata={"skill_categories": ["Programming", "Web Development", "Databases"]}
)

experience_section = PortfolioSection(
    title="Professional Experience",
    content="3 years as Software Engineer at TechCorp...",
    type="experience", 
    order=2
)

# Create complete portfolio
portfolio = Portfolio(
    user_id="user-123",
    template_type="engineer",
    sections=[skills_section, experience_section],
    generated_at=datetime.now()
)

# Create generation request
request = PortfolioGenerationRequest(
    profile_data=user_profile,
    template_type="dynamic",
    sections=["skills", "experience", "projects"]
)
```

## Model Development Patterns

### Creating New Models

1. **Define the Pydantic model**:

```python
# models/my_new_model.py
from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class StatusEnum(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"

class MyNewModel(BaseModel):
    """Model description and purpose"""
    
    # Required fields
    id: str = Field(..., description="Unique identifier")
    name: str = Field(..., min_length=1, max_length=100, description="Display name")
    status: StatusEnum = Field(default=StatusEnum.PENDING, description="Current status")
    
    # Optional fields
    description: Optional[str] = Field(None, max_length=500, description="Optional description")
    tags: List[str] = Field(default_factory=list, description="Associated tags")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    
    # Custom validators
    @validator('name')
    def validate_name(cls, v):
        """Custom name validation"""
        if not v.strip():
            raise ValueError('Name cannot be empty')
        return v.strip().title()
    
    @validator('tags')
    def validate_tags(cls, v):
        """Custom tags validation"""
        # Remove duplicates and empty tags
        return list(set(tag.strip().lower() for tag in v if tag.strip()))
    
    # Configuration
    class Config:
        extra = "forbid"                    # Prevent additional fields
        validate_assignment = True          # Validate on assignment
        use_enum_values = True             # Use enum values in serialization
        json_encoders = {
            datetime: lambda v: v.isoformat()  # Custom datetime encoding
        }
        schema_extra = {                   # OpenAPI schema customization
            "example": {
                "id": "model-123",
                "name": "Example Model",
                "status": "active",
                "description": "This is an example model",
                "tags": ["example", "test"]
            }
        }
```

2. **Add model validation tests**:

```python
# tests/unit/models/test_my_new_model.py
import pytest
from pydantic import ValidationError
from models.my_new_model import MyNewModel, StatusEnum

def test_valid_model():
    """Test valid model creation"""
    model = MyNewModel(
        id="test-123",
        name="Test Model",
        status=StatusEnum.ACTIVE
    )
    
    assert model.id == "test-123"
    assert model.name == "Test Model"
    assert model.status == StatusEnum.ACTIVE

def test_required_fields():
    """Test required field validation"""
    with pytest.raises(ValidationError) as exc_info:
        MyNewModel()
    
    errors = exc_info.value.errors()
    required_fields = [error['loc'][0] for error in errors]
    assert 'id' in required_fields
    assert 'name' in required_fields

def test_field_validation():
    """Test custom field validation"""
    # Test name validation
    model = MyNewModel(id="test", name="  test name  ")
    assert model.name == "Test Name"  # Should be stripped and titled
    
    # Test invalid name
    with pytest.raises(ValidationError):
        MyNewModel(id="test", name="   ")
```

### Request/Response Models

```python
# models/api_models.py
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class BaseRequest(BaseModel):
    """Base request model with common fields"""
    request_id: Optional[str] = Field(None, description="Optional request identifier")
    
    class Config:
        extra = "forbid"

class BaseResponse(BaseModel):
    """Base response model with common fields"""
    success: bool = Field(..., description="Request success status")
    message: Optional[str] = Field(None, description="Response message")
    timestamp: datetime = Field(default_factory=datetime.now, description="Response timestamp")
    
    class Config:
        extra = "allow"  # Allow additional response fields

class PaginatedResponse(BaseResponse):
    """Response model for paginated data"""
    data: List[Any] = Field(default_factory=list, description="Response data")
    pagination: Dict[str, Any] = Field(default_factory=dict, description="Pagination info")
    
    @validator('pagination')
    def validate_pagination(cls, v):
        """Ensure pagination has required fields"""
        required_fields = ['page', 'per_page', 'total', 'pages']
        for field in required_fields:
            if field not in v:
                v[field] = 0
        return v

class ErrorResponse(BaseResponse):
    """Error response model"""
    success: bool = Field(default=False, description="Always false for errors")
    error_code: str = Field(..., description="Error code")
    error_details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
```

### Model Inheritance Patterns

```python
# models/base_models.py
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
import uuid

class TimestampedModel(BaseModel):
    """Base model with timestamp fields"""
    created_at: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    
    def mark_updated(self):
        """Mark model as updated"""
        self.updated_at = datetime.now()

class IdentifiableModel(TimestampedModel):
    """Base model with ID and timestamps"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique identifier")

class UserOwnedModel(IdentifiableModel):
    """Base model for user-owned resources"""
    user_id: str = Field(..., description="Owner user ID")
    
    def is_owned_by(self, user_id: str) -> bool:
        """Check if model is owned by user"""
        return self.user_id == user_id

# Example usage
class UserDocument(UserOwnedModel):
    """User document model inheriting common fields"""
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(...)
    document_type: str = Field(...)
    
    # Inherits: id, user_id, created_at, updated_at
```

### Validation Patterns

```python
# Custom validators
from pydantic import validator, root_validator
import re

class UserRegistration(BaseModel):
    email: str
    password: str
    confirm_password: str
    age: int
    
    @validator('email')
    def validate_email(cls, v):
        """Email format validation"""
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, v):
            raise ValueError('Invalid email format')
        return v.lower()
    
    @validator('password')
    def validate_password(cls, v):
        """Password strength validation"""
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters')
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain uppercase letter')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain lowercase letter')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain digit')
        return v
    
    @validator('age')
    def validate_age(cls, v):
        """Age range validation"""
        if v < 13:
            raise ValueError('Must be at least 13 years old')
        if v > 120:
            raise ValueError('Invalid age')
        return v
    
    @root_validator
    def validate_password_match(cls, values):
        """Validate password confirmation"""
        password = values.get('password')
        confirm_password = values.get('confirm_password')
        
        if password and confirm_password and password != confirm_password:
            raise ValueError('Passwords do not match')
        
        return values
```

## Model Serialization and Deserialization

### Custom Serialization

```python
# models/serialization_examples.py
from pydantic import BaseModel
from datetime import datetime
from typing import Any, Dict
import json

class SerializationModel(BaseModel):
    name: str
    created_at: datetime
    metadata: Dict[str, Any]
    
    class Config:
        # Custom JSON encoders
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            # Add more custom encoders as needed
        }
    
    def to_dict(self, exclude_none: bool = True) -> Dict[str, Any]:
        """Convert to dictionary with options"""
        return self.dict(exclude_none=exclude_none)
    
    def to_api_response(self) -> Dict[str, Any]:
        """Convert to API response format"""
        data = self.dict()
        data['created_at'] = self.created_at.isoformat()
        return data
    
    @classmethod
    def from_database_row(cls, row: Dict[str, Any]) -> 'SerializationModel':
        """Create model from database row"""
        # Handle database-specific transformations
        if 'created_at' in row and isinstance(row['created_at'], str):
            row['created_at'] = datetime.fromisoformat(row['created_at'])
        
        return cls(**row)
    
    def to_database_row(self) -> Dict[str, Any]:
        """Convert to database row format"""
        data = self.dict()
        # Handle database-specific transformations
        if self.metadata:
            data['metadata'] = json.dumps(self.metadata)
        return data
```

### Model Updates and Partial Updates

```python
# models/update_patterns.py
from pydantic import BaseModel
from typing import Optional, Dict, Any

class UserProfileUpdate(BaseModel):
    """Model for partial user profile updates"""
    name: Optional[str] = None
    email: Optional[str] = None
    current_role: Optional[str] = None
    skills: Optional[List[str]] = None
    location: Optional[str] = None
    
    class Config:
        extra = "forbid"
    
    def get_update_fields(self) -> Dict[str, Any]:
        """Get only fields that are not None"""
        return {k: v for k, v in self.dict().items() if v is not None}
    
    def apply_to_profile(self, profile: UserProfile) -> UserProfile:
        """Apply updates to existing profile"""
        update_data = self.get_update_fields()
        
        for field, value in update_data.items():
            setattr(profile, field, value)
        
        profile.updated_at = datetime.now()
        return profile

# Usage example
existing_profile = UserProfile(name="John", email="john@example.com")
update = UserProfileUpdate(name="John Doe", skills=["Python", "JavaScript"])
updated_profile = update.apply_to_profile(existing_profile)
```

## Advanced Model Features

### Model Composition

```python
# models/composition.py
from pydantic import BaseModel
from typing import List, Optional

class Address(BaseModel):
    street: str
    city: str
    state: str
    zip_code: str
    country: str = "USA"

class ContactInfo(BaseModel):
    email: str
    phone: Optional[str] = None
    address: Optional[Address] = None

class Company(BaseModel):
    name: str
    industry: str
    size: str
    contact_info: ContactInfo
    founded: Optional[int] = None
    
    # Nested model access
    @property
    def email(self) -> str:
        return self.contact_info.email
    
    @property
    def full_address(self) -> Optional[str]:
        if self.contact_info.address:
            addr = self.contact_info.address
            return f"{addr.street}, {addr.city}, {addr.state} {addr.zip_code}"
        return None
```

### Dynamic Models

```python
# models/dynamic.py
from pydantic import BaseModel, create_model
from typing import Dict, Any, Type

def create_dynamic_profile_model(field_definitions: Dict[str, Any]) -> Type[BaseModel]:
    """Create dynamic model based on field definitions"""
    fields = {}
    
    for field_name, field_config in field_definitions.items():
        field_type = field_config.get('type', str)
        field_default = field_config.get('default', None)
        field_required = field_config.get('required', False)
        
        if field_required:
            fields[field_name] = (field_type, ...)
        else:
            fields[field_name] = (field_type, field_default)
    
    return create_model('DynamicProfile', **fields)

# Usage
profile_fields = {
    'name': {'type': str, 'required': True},
    'age': {'type': int, 'default': None},
    'skills': {'type': List[str], 'default': []}
}

DynamicProfile = create_dynamic_profile_model(profile_fields)
profile = DynamicProfile(name="John", skills=["Python"])
```

## Testing Models

### Unit Testing Models

```python
# tests/unit/models/test_profile_models.py
import pytest
from pydantic import ValidationError
from models.profile import UserProfile, ChatMessage, ChatResponse

class TestUserProfile:
    def test_valid_profile_creation(self):
        profile = UserProfile(
            name="John Doe",
            email="john@example.com",
            current_role="Engineer"
        )
        assert profile.name == "John Doe"
        assert profile.email == "john@example.com"
    
    def test_profile_serialization(self):
        profile = UserProfile(name="John", skills=["Python", "Java"])
        
        # Test dict serialization
        profile_dict = profile.dict()
        assert profile_dict['name'] == "John"
        assert "Python" in profile_dict['skills']
        
        # Test JSON serialization
        profile_json = profile.json()
        assert isinstance(profile_json, str)
    
    def test_profile_validation(self):
        # Test invalid email (if email validation is implemented)
        with pytest.raises(ValidationError):
            UserProfile(email="invalid-email")
    
    def test_profile_defaults(self):
        profile = UserProfile()
        assert profile.skills == []
        assert profile.profile_completion_score == 0.0

class TestChatModels:
    def test_chat_message_creation(self):
        message = ChatMessage(
            content="Hello",
            session_id="session-123"
        )
        assert message.content == "Hello"
        assert message.session_id == "session-123"
    
    def test_chat_response_with_suggestions(self):
        response = ChatResponse(
            message="Hi there!",
            extracted_fields={"intent": "greeting"},
            profile_completion={},
            session_id="session-123",
            pending_suggestions=[
                {"field": "name", "value": "John", "confidence": 0.9}
            ]
        )
        assert len(response.pending_suggestions) == 1
        assert response.pending_suggestions[0]["field"] == "name"
```

### Integration Testing with Database

```python
# tests/integration/test_model_database.py
import pytest
from models.profile import UserProfile
from utils.db_auth import sync_profile_to_database, get_user_profile

@pytest.mark.asyncio
async def test_profile_database_roundtrip():
    """Test saving and loading profile from database"""
    
    # Create profile
    original_profile = UserProfile(
        name="Test User",
        email="test@example.com",
        skills=["Python", "JavaScript"],
        current_role="Engineer"
    )
    
    # Save to database
    success = await sync_profile_to_database(
        user_id="test-user",
        email="test@example.com",
        profile_data=original_profile.dict()
    )
    assert success
    
    # Load from database
    loaded_profile_data = await get_user_profile("test-user")
    assert loaded_profile_data is not None
    
    # Reconstruct model
    loaded_profile = UserProfile(**loaded_profile_data)
    
    # Verify data integrity
    assert loaded_profile.name == original_profile.name
    assert loaded_profile.email == original_profile.email
    assert loaded_profile.skills == original_profile.skills
```

## Best Practices

1. **Type Safety**: Use comprehensive type hints and validation
2. **Documentation**: Document model fields and their purposes
3. **Validation**: Implement custom validators for business rules
4. **Serialization**: Provide methods for different serialization needs
5. **Testing**: Test models thoroughly with various inputs
6. **Inheritance**: Use model inheritance for common patterns
7. **Configuration**: Use Config class for model behavior
8. **Versioning**: Consider model versioning for API compatibility
9. **Performance**: Keep models lightweight and focused
10. **Security**: Validate and sanitize all input data

## Common Model Tasks

### Adding New Fields

1. Add field to model with appropriate type and validation
2. Update database schema if needed
3. Provide migration for existing data
4. Update serialization methods
5. Add tests for new field validation

### Model Versioning

1. Create new model versions when breaking changes occur
2. Provide backward compatibility when possible
3. Document version differences
4. Implement version-specific serialization

### Complex Validations

1. Use `@validator` for single field validation
2. Use `@root_validator` for cross-field validation
3. Implement custom validation classes for reusable logic
4. Provide clear error messages for validation failures