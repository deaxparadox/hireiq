import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from services.intelligence import labor_market_research_service as lmr_service


@pytest.mark.asyncio
async def test_generate_labor_market_research_reads_ontology_cache_object(monkeypatch):
    """LMR should use OntologyCache attributes instead of dict-style cache.get()."""
    fake_cache = SimpleNamespace(
        profession_taxonomy={
            "professions": {
                "software_engineer": {
                    "industries": {
                        "financial_services": 0.4,
                        "software": 0.25,
                    }
                }
            }
        },
        industry_taxonomy={
            "industries": {
                "financial_services": {"name": "Financial Services"},
                "software": {"name": "Software"},
            }
        },
    )

    monkeypatch.setattr(lmr_service, "get_ontology_cache", lambda: fake_cache)

    result = await lmr_service.generate_labor_market_research(
        {"target_role": "Software Engineer", "target_industry": "Financial Services"}
    )

    assert result["top_industries"][0]["name"] == "Financial Services"
    assert result["top_industries"][0]["employment_share"] == 0.4
    assert "financial_services" in result["recommended_categories"]
