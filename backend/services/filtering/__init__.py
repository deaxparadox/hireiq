"""
Fact-based filtering service.

This module provides fact-based filtering to remove impossible jobs
and flag uncertain ones.

Public API:
- FactFilterService: Main service class
- create_fact_filter_service: Factory function

Models:
- Job, UserProfile, FilterResult: Typed data structures
- FilterFlag, RemovalReason: Enums for flags and reasons

Usage:
    from services.filtering import FactFilterService

    service = FactFilterService()
    result = service.filter(jobs, user)
"""

from .fact_filter_service import FactFilterService, create_fact_filter_service
from .models import (
    Job,
    UserProfile,
    FilterResult,
    FilterFlag,
    RemovalReason,
    RemovedJob,
    FlaggedJob,
)

__all__ = [
    # Service
    "FactFilterService",
    "create_fact_filter_service",
    # Models
    "Job",
    "UserProfile",
    "FilterResult",
    "FilterFlag",
    "RemovalReason",
    "RemovedJob",
    "FlaggedJob",
]
