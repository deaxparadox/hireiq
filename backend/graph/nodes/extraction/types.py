# backend/graph/nodes/extraction/types.py
"""
Typed dataclasses for extraction results.

This module provides structured containers for extraction outputs,
enabling better type safety and IDE support.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional


@dataclass
class ExtractionResult:
    """
    Typed container for extraction node output.

    Replaces the ad-hoc dict structure with a typed dataclass.
    All fields have defaults to support partial construction.
    """
    # Core required fields
    success: bool = False
    intent: str = "unclear"
    confidence: float = 0.0
    extracted_fields: Dict[str, Any] = field(default_factory=dict)
    validation_errors: List[str] = field(default_factory=list)
    processing_time: float = 0.0
    gemini_calls: int = 0
    fallback_used: bool = False

    # Enhanced quality metadata (from calibration)
    quality: str = "unknown"
    method: str = ""
    agreement: str = ""
    pattern_analysis: Optional[Dict] = None
    llm_analysis: Optional[Dict] = None
    confidence_factors: Optional[Dict] = None

    # Continuation/context metadata
    continuation_metadata: Optional[Dict] = None
    processing_metadata: Optional[Dict] = None

    # Additional context
    reasoning: str = ""
    context_used: List[str] = field(default_factory=list)
    ambiguities: List[str] = field(default_factory=list)
    raw_entities: Dict[str, Any] = field(default_factory=dict)

    # Error tracking
    primary_error_id: Optional[str] = None
    confidence_level: str = "unknown"

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dict for backward compatibility with existing code.

        Filters out None values to match previous behavior where
        optional keys were simply absent.
        """
        result = {}
        for key, value in self.__dict__.items():
            if value is not None:
                # Handle dataclass field defaults (empty lists/dicts)
                if isinstance(value, (list, dict)) and not value:
                    # Include empty extracted_fields and validation_errors
                    # as they are expected by downstream code
                    if key in ('extracted_fields', 'validation_errors'):
                        result[key] = value
                else:
                    result[key] = value
        return result

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ExtractionResult":
        """
        Create from existing dict for backward compatibility.

        Ignores keys that aren't valid dataclass fields.
        """
        valid_keys = cls.__dataclass_fields__.keys()
        filtered = {k: v for k, v in d.items() if k in valid_keys}
        return cls(**filtered)

    def is_successful(self) -> bool:
        """Check if extraction completed successfully."""
        return self.success and self.confidence > 0.0

    def has_entities(self) -> bool:
        """Check if any entities were extracted."""
        return bool(self.extracted_fields)
