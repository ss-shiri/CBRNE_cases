"""
Research module for CBRNE_cases.

Provides tools for:
- Public web research
- Source verification
- Evidence management
"""

from .web_search import WebSearch
from .source_verification import SourceVerifier
from .evidence import EvidenceManager

__all__ = [
    "WebSearch",
    "SourceVerifier",
    "EvidenceManager",
]
