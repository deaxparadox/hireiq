# services/enrichment/__init__.py
"""Result enrichment domain services."""

from services.enrichment.company_enrichment_service import CompanyEnrichmentService

__all__ = [
    "CompanyEnrichmentService",
]
