"""
Ontology Adapter

Provides unified access to ontology data regardless of underlying field names.
This adapter layer abstracts away field name variations (e.g., weight vs employment_share)
and provides a consistent interface for graph-walk operations.

Usage:
    from core.ontology_adapter import OntologyAdapter

    adapter = OntologyAdapter()

    # Get weight from edge (handles weight, employment_share, importance)
    weight = adapter.get_weight(edge)

    # Get to_key from edge (handles to_key, industry_key, profession_key)
    to_key = adapter.get_to_key(edge)

    # Get display name
    name = adapter.get_to_name(edge)
"""

from typing import Any, Dict, List, Optional, Union


class OntologyAdapter:
    """
    Unified adapter for ontology field access.

    Abstracts away field name variations across different mapping files:
    - weight: weight, employment_share, importance, relevance
    - to_key: to_key, industry_key, profession_key, skill_id
    - to_name: to_name, industry, profession, skill_name
    """

    # Field name mappings (priority order - first match wins)
    WEIGHT_FIELDS = ["weight", "employment_share", "importance", "relevance", "score"]
    KEY_FIELDS = ["to_key", "industry_key", "profession_key", "skill_id", "id"]
    NAME_FIELDS = ["to_name", "industry", "profession", "skill_name", "name", "canonical_name"]

    def get_weight(self, edge: Dict[str, Any]) -> Optional[float]:
        """
        Get weight from edge, checking multiple field names.

        Returns:
            float if found, None if not present or null
        """
        for field in self.WEIGHT_FIELDS:
            if field in edge:
                value = edge[field]
                if value is not None:
                    # Handle string importance values
                    if isinstance(value, str):
                        return self._importance_to_weight(value)
                    return float(value)
        return None

    def get_to_key(self, edge: Dict[str, Any]) -> Optional[str]:
        """
        Get to_key from edge, checking multiple field names.

        Returns:
            str key if found, None otherwise
        """
        for field in self.KEY_FIELDS:
            if field in edge and edge[field]:
                return str(edge[field])
        return None

    def get_to_name(self, edge: Dict[str, Any]) -> Optional[str]:
        """
        Get display name from edge, checking multiple field names.

        Returns:
            str name if found, None otherwise
        """
        for field in self.NAME_FIELDS:
            if field in edge and edge[field]:
                return str(edge[field])
        return None

    def has_weight(self, edge: Dict[str, Any]) -> bool:
        """Check if edge has any weight-like field (even if null)."""
        return any(field in edge for field in self.WEIGHT_FIELDS)

    def has_to_key(self, edge: Dict[str, Any]) -> bool:
        """Check if edge has any to_key-like field."""
        return any(field in edge and edge[field] for field in self.KEY_FIELDS)

    def normalize_edge(self, edge: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a normalized copy of edge with standard field names.

        Does NOT modify original edge. Returns new dict with:
        - to_key: normalized key
        - to_name: normalized name
        - weight: normalized weight

        Original fields are preserved.
        """
        normalized = dict(edge)  # Copy original

        # Add normalized fields if not present
        if "to_key" not in normalized:
            key = self.get_to_key(edge)
            if key:
                normalized["to_key"] = key

        if "to_name" not in normalized:
            name = self.get_to_name(edge)
            if name:
                normalized["to_name"] = name

        if "weight" not in normalized:
            weight = self.get_weight(edge)
            normalized["weight"] = weight  # Can be None

        return normalized

    def _importance_to_weight(self, importance: str) -> float:
        """Convert string importance to numeric weight."""
        mapping = {
            "critical": 1.0,
            "high": 0.8,
            "medium": 0.5,
            "low": 0.3,
            "optional": 0.1,
        }
        return mapping.get(importance.lower(), 0.5)


# Singleton instance
_adapter: Optional[OntologyAdapter] = None


def get_adapter() -> OntologyAdapter:
    """Get or create singleton adapter instance."""
    global _adapter
    if _adapter is None:
        _adapter = OntologyAdapter()
    return _adapter
