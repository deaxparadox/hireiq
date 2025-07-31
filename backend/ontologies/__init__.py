# backend/ontologies/__init__.py
"""
Ontologies package for Career Advisor Bot
"""

from .schema_manager import industry_schema
from .global_sme_ontology import GlobalSMEOntology

__all__ = ['industry_schema', 'GlobalSMEOntology']
