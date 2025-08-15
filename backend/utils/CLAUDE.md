# CLAUDE.md - Utils Module

This file provides guidance to Claude Code (claude.ai/code) when working with the utils module, which contains utility functions, helpers, and support services.

## Module Overview

The `backend/utils/` module contains utility functions and helper classes that provide common functionality used across the application. These utilities handle database operations, data processing, authentication, and various support functions.

## Utility Files

### Database Authentication (`db_auth.py`)

Core database operations and user authentication management.

#### DatabaseAuthManager Class

Main class for handling all database operations with Supabase.

**Key Methods:**
- **`is_available()`** - Check if database connection is available
- **`get_migration_status()`** - Get current database schema status
- **`test_connection()`** - Test database connectivity and operations

#### User Management Functions

**Session Management:**
- **`migrate_session_to_user(thread_id, user_id)`** - Migrate anonymous session to authenticated user
- **`create_user_session(thread_id, user_id)`** - Create new authenticated user session

**Profile Operations:**
- **`sync_profile_to_database(user_id, email, profile_data)`** - Save user profile data to database
- **`get_user_profile(user_id)`** - Retrieve user profile from database
- **`calculate_profile_completion(profile_data)`** - Calculate profile completeness percentage

**Analytics Functions:**
- **`log_user_interaction(thread_id, user_id, interaction_data)`** - Log detailed interaction data
- **`get_user_interaction_history(user_id, limit)`** - Get user's interaction history
- **`get_user_search_patterns(user_id, days)`** - Analyze user search behavior
- **`get_user_industry_patterns(user_id, days)`** - Analyze user industry preferences
- **`get_user_engagement_metrics(user_id)`** - Get user engagement statistics

#### Usage Examples

```python
from utils.db_auth import DatabaseAuthManager, sync_profile_to_database

# Initialize database manager
db_manager = DatabaseAuthManager()

# Check availability
if db_manager.is_available():
    # Sync user profile
    success = await sync_profile_to_database(
        user_id="user-123",
        email="user@example.com", 
        profile_data={"name": "John", "role": "Engineer"}
    )
    
    # Get user profile
    profile = await get_user_profile("user-123")
    
    # Log interaction
    await log_user_interaction(
        thread_id="conv-456",
        user_id="user-123",
        interaction_data={
            "action": "search_companies",
            "intent": "find_jobs",
            "success": True
        }
    )
```

### Profile Data Sanitization (`profile_sanitizer.py`)

Handles profile data cleaning and preparation for frontend consumption.

#### Key Functions

- **`prepare_profile_for_frontend(profile)`** - Sanitize and format profile data for frontend
- **`prepare_extracted_for_profile(extracted)`** - Clean extracted data for profile updates
- **`sanitize_field_value(value, field_type)`** - Clean individual field values
- **`validate_profile_data(profile_data)`** - Validate profile data structure

#### Usage Examples

```python
from utils.profile_sanitizer import prepare_profile_for_frontend, prepare_extracted_for_profile

# Clean profile for frontend
raw_profile = {"name": "John", "skills": ["Python", None, ""], "location": ""}
clean_profile = prepare_profile_for_frontend(raw_profile)
# Result: {"name": "John", "skills": ["Python"]}

# Clean extracted data
extracted_data = {"role": "software engineer", "skills": "python, react, "}
clean_extracted = prepare_extracted_for_profile(extracted_data)
# Result: {"role": "Software Engineer", "skills": ["Python", "React"]}
```

### Behavioral Analysis (`behavioral_analysis.py`)

Analyzes user behavior patterns and provides insights for personalization.

#### Key Functions

- **`analyze_conversation_patterns(user_interactions)`** - Analyze conversation behavior patterns
- **`identify_user_preferences(search_history, interactions)`** - Identify user preferences from behavior
- **`calculate_engagement_score(interactions)`** - Calculate user engagement metrics
- **`detect_career_intent_changes(historical_data)`** - Detect changes in career intentions
- **`generate_personalization_insights(user_data)`** - Generate insights for personalized responses

#### Usage Examples

```python
from utils.behavioral_analysis import analyze_conversation_patterns, identify_user_preferences

# Analyze user behavior
interactions = await get_user_interaction_history("user-123")
patterns = analyze_conversation_patterns(interactions)

# Identify preferences
search_history = await get_user_search_patterns("user-123", days=30)
preferences = identify_user_preferences(search_history, interactions)

# Use insights for personalization
insights = generate_personalization_insights({
    "patterns": patterns,
    "preferences": preferences,
    "profile": user_profile
})
```

### Schema Management CLI (`schema_management_cli.py`)

Command-line interface for managing industry schemas and ontologies.

#### Key Functions

- **`load_schema_from_file(file_path)`** - Load schema from JSON file
- **`validate_schema_structure(schema_data)`** - Validate schema structure
- **`update_schema_database(schema_data)`** - Update schema in database
- **`export_schema_to_file(output_path)`** - Export current schema to file
- **`generate_schema_report()`** - Generate schema usage report

#### CLI Commands

```bash
# Load new schema
python utils/schema_management_cli.py load --file=new_schema.json

# Validate schema
python utils/schema_management_cli.py validate --schema=industry_schema

# Export current schema
python utils/schema_management_cli.py export --output=backup_schema.json

# Generate report
python utils/schema_management_cli.py report
```

## Utility Development Patterns

### Creating New Utility Functions

1. **Identify the utility category** (data processing, validation, formatting, etc.)
2. **Create the utility function**:

```python
# utils/my_utility.py
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

def process_data(input_data: Dict[str, Any], options: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Process data with specified options
    
    Args:
        input_data: Raw input data to process
        options: Optional processing parameters
        
    Returns:
        Processed data dictionary
        
    Raises:
        ValueError: If input data is invalid
        ProcessingError: If processing fails
    """
    try:
        # Validate input
        if not input_data:
            raise ValueError("Input data cannot be empty")
        
        # Set default options
        options = options or {}
        max_items = options.get("max_items", 100)
        
        # Process data
        logger.info(f"Processing {len(input_data)} items")
        result = _perform_processing(input_data, max_items)
        
        logger.info(f"Processing complete, generated {len(result)} items")
        return result
        
    except Exception as e:
        logger.error(f"Data processing failed: {e}")
        raise

def _perform_processing(data: Dict[str, Any], max_items: int) -> Dict[str, Any]:
    """Private helper function for core processing"""
    # Implementation details
    return {}
```

3. **Add comprehensive tests**:

```python
# tests/unit/utils/test_my_utility.py
import pytest
from utils.my_utility import process_data

def test_process_data_success():
    input_data = {"items": ["a", "b", "c"]}
    result = process_data(input_data)
    assert result is not None

def test_process_data_empty_input():
    with pytest.raises(ValueError):
        process_data({})

def test_process_data_with_options():
    input_data = {"items": list(range(200))}
    options = {"max_items": 50}
    result = process_data(input_data, options)
    assert len(result["items"]) <= 50
```

### Data Validation Utilities

```python
# utils/validation.py
from typing import Any, Dict, List, Optional
import re

def validate_email(email: str) -> bool:
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_profile_field(field_name: str, value: Any, field_config: Dict) -> bool:
    """Validate profile field according to configuration"""
    if field_config.get("required", False) and not value:
        return False
    
    field_type = field_config.get("type", "string")
    
    if field_type == "string" and not isinstance(value, str):
        return False
    elif field_type == "list" and not isinstance(value, list):
        return False
    elif field_type == "number" and not isinstance(value, (int, float)):
        return False
    
    # Check constraints
    if "min_length" in field_config and len(str(value)) < field_config["min_length"]:
        return False
    if "max_length" in field_config and len(str(value)) > field_config["max_length"]:
        return False
    
    return True

def sanitize_input(input_data: Dict[str, Any], allowed_fields: List[str]) -> Dict[str, Any]:
    """Remove disallowed fields and sanitize values"""
    sanitized = {}
    
    for field in allowed_fields:
        if field in input_data:
            value = input_data[field]
            
            # Basic sanitization
            if isinstance(value, str):
                value = value.strip()
                if not value:  # Remove empty strings
                    continue
            elif isinstance(value, list):
                value = [item for item in value if item]  # Remove empty items
                if not value:  # Remove empty lists
                    continue
            
            sanitized[field] = value
    
    return sanitized
```

### Data Formatting Utilities

```python
# utils/formatters.py
from datetime import datetime
from typing import Any, Dict, List, Optional

def format_currency(amount: float, currency: str = "USD") -> str:
    """Format currency amount"""
    if currency == "USD":
        return f"${amount:,.2f}"
    return f"{amount:,.2f} {currency}"

def format_date(date_obj: datetime, format_type: str = "short") -> str:
    """Format date according to specified type"""
    if format_type == "short":
        return date_obj.strftime("%m/%d/%Y")
    elif format_type == "long":
        return date_obj.strftime("%B %d, %Y")
    elif format_type == "iso":
        return date_obj.isoformat()
    else:
        return str(date_obj)

def format_list_for_display(items: List[str], max_items: int = 3) -> str:
    """Format list for user-friendly display"""
    if not items:
        return ""
    
    if len(items) <= max_items:
        return ", ".join(items)
    else:
        displayed = ", ".join(items[:max_items])
        remaining = len(items) - max_items
        return f"{displayed} and {remaining} more"

def format_percentage(value: float, decimal_places: int = 1) -> str:
    """Format decimal as percentage"""
    return f"{value * 100:.{decimal_places}f}%"
```

### Caching Utilities

```python
# utils/cache.py
import time
from typing import Any, Dict, Optional
from functools import wraps
import json
import hashlib

class SimpleCache:
    """Simple in-memory cache with TTL support"""
    
    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._timestamps: Dict[str, float] = {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get value from cache"""
        if key in self._cache:
            return self._cache[key]
        return default
    
    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """Set value in cache with TTL"""
        self._cache[key] = value
        self._timestamps[key] = time.time() + ttl
    
    def is_expired(self, key: str) -> bool:
        """Check if cache entry is expired"""
        if key not in self._timestamps:
            return True
        return time.time() > self._timestamps[key]
    
    def clear_expired(self) -> None:
        """Remove expired entries"""
        expired_keys = [
            key for key in self._timestamps
            if self.is_expired(key)
        ]
        for key in expired_keys:
            self._cache.pop(key, None)
            self._timestamps.pop(key, None)

def cache_result(ttl: int = 3600):
    """Decorator to cache function results"""
    cache = SimpleCache()
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            key_data = {"args": args, "kwargs": kwargs}
            key_str = json.dumps(key_data, sort_keys=True)
            cache_key = hashlib.md5(key_str.encode()).hexdigest()
            
            # Check cache
            if not cache.is_expired(cache_key):
                cached_result = cache.get(cache_key)
                if cached_result is not None:
                    return cached_result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            return result
        
        return wrapper
    return decorator

# Usage example
@cache_result(ttl=1800)  # Cache for 30 minutes
def expensive_calculation(data: Dict) -> Dict:
    """Expensive calculation that benefits from caching"""
    # Simulate expensive operation
    time.sleep(1)
    return {"result": f"processed_{len(data)}_items"}
```

## Configuration Utilities

```python
# utils/config_loader.py
import os
import json
from typing import Any, Dict, Optional
from pathlib import Path

def load_config_file(config_path: str) -> Dict[str, Any]:
    """Load configuration from JSON file"""
    path = Path(config_path)
    
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(path, 'r') as f:
        return json.load(f)

def get_env_config(prefix: str = "") -> Dict[str, Any]:
    """Get configuration from environment variables"""
    config = {}
    
    for key, value in os.environ.items():
        if prefix and not key.startswith(prefix):
            continue
        
        # Remove prefix
        config_key = key[len(prefix):].lower() if prefix else key.lower()
        
        # Try to parse as JSON, fallback to string
        try:
            config[config_key] = json.loads(value)
        except (json.JSONDecodeError, TypeError):
            config[config_key] = value
    
    return config

def merge_configs(*configs: Dict[str, Any]) -> Dict[str, Any]:
    """Merge multiple configuration dictionaries"""
    merged = {}
    
    for config in configs:
        merged.update(config)
    
    return merged
```

## Testing Utilities

```python
# utils/test_helpers.py
import pytest
from typing import Any, Dict, List
import asyncio
from unittest.mock import AsyncMock, MagicMock

def create_mock_profile(overrides: Optional[Dict] = None) -> Dict[str, Any]:
    """Create mock user profile for testing"""
    base_profile = {
        "name": "Test User",
        "email": "test@example.com",
        "role": "Software Engineer",
        "skills": ["Python", "JavaScript"],
        "location": "San Francisco",
        "years_experience": 3
    }
    
    if overrides:
        base_profile.update(overrides)
    
    return base_profile

def create_mock_companies(count: int = 5) -> List[Dict[str, Any]]:
    """Create mock company data for testing"""
    companies = []
    
    for i in range(count):
        companies.append({
            "id": f"company-{i}",
            "name": f"Company {i}",
            "industry": "Technology",
            "location": "San Francisco",
            "size": "100-500",
            "description": f"Description for Company {i}"
        })
    
    return companies

async def run_async_test(async_func, *args, **kwargs):
    """Helper to run async functions in tests"""
    return await async_func(*args, **kwargs)

class MockDatabase:
    """Mock database for testing"""
    
    def __init__(self):
        self.data = {}
        self.call_log = []
    
    async def get(self, table: str, id: str) -> Optional[Dict]:
        """Mock database get operation"""
        self.call_log.append(("get", table, id))
        return self.data.get(f"{table}:{id}")
    
    async def set(self, table: str, id: str, data: Dict) -> bool:
        """Mock database set operation"""
        self.call_log.append(("set", table, id, data))
        self.data[f"{table}:{id}"] = data
        return True
    
    async def query(self, table: str, filters: Dict) -> List[Dict]:
        """Mock database query operation"""
        self.call_log.append(("query", table, filters))
        # Simple mock implementation
        return [v for k, v in self.data.items() if k.startswith(f"{table}:")]
```

## Best Practices

1. **Single Responsibility**: Each utility should handle one specific task
2. **Type Hints**: Use comprehensive type hints for all functions
3. **Error Handling**: Provide clear error messages and appropriate exceptions
4. **Documentation**: Document complex utility functions with examples
5. **Testing**: Create unit tests for all utility functions
6. **Performance**: Consider caching for expensive operations
7. **Logging**: Add appropriate logging for debugging
8. **Configuration**: Use configuration for customizable behavior
9. **Validation**: Validate inputs and sanitize outputs
10. **Reusability**: Design utilities to be reusable across the application

## Common Utility Tasks

### Adding Database Operations

1. Extend `DatabaseAuthManager` class in `db_auth.py`
2. Add appropriate error handling
3. Include logging for debugging
4. Create unit tests with mock database
5. Update integration tests

### Creating Data Processors

1. Create new utility file in `utils/`
2. Implement processing functions with type hints
3. Add validation and error handling
4. Create comprehensive tests
5. Document usage examples

### Adding Validation Logic

1. Extend `validation.py` with new validation functions
2. Include configuration-based validation
3. Provide clear error messages
4. Test edge cases thoroughly
5. Integrate with existing validation pipeline