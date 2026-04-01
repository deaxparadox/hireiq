# backend/routes/schema_routes.py
"""
Schema/ontology endpoints: industries list and normalize.
Extracted from main.py to slim main (client feedback refactor).
"""

import logging
from fastapi import APIRouter, HTTPException

logger = logging.getLogger(__name__)

router = APIRouter(tags=["schema"])


@router.get("/api/schema/industries")
async def list_industries():
    """List all normalized industries"""
    try:
        from ontologies.schema_manager import industry_schema
        industries = industry_schema.get_all_industries()
        return {
            "count": len(industries),
            "industries": industries,
            "status": "success"
        }
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; schema lookups can fail for expected dependency/shape issues.
        logger.error(f"❌ LIST_INDUSTRIES FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list industries: {str(e)}")


@router.post("/api/schema/normalize")
async def normalize_term(term: str):
    """Normalize an industry term"""
    try:
        from ontologies.schema_manager import industry_schema
        result = industry_schema.normalize(term)
        return {
            "original": term,
            "normalized": result.normalized,
            "confidence": result.confidence,
            "method": result.method,
            "status": "success"
        }
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; normalization can fail for expected dependency/shape issues.
        logger.error(f"❌ NORMALIZE_TERM FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to normalize term: {str(e)}")
