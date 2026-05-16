import os
import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Optional

LOG = logging.getLogger(__name__)

class WaterfallEnrichmentService:
    """
    Enrichissement en cascade Apollo-style.
    S'arrête dès qu'une source répond avec succès avec un score de confiance élevé.
    """
    
    SOURCES_PRIORITY = [
        "local_cache",      # Sources déjà connues en DB
        "hunter_io",       # Email finder (25 req/mois free)
        "clearbit_reveal", # Company data (free tier)
        "linkedin_public", # Scraping public profile
        "whois_lookup",    # Domain info
    ]
    
    def __init__(self, db_conn=None):
        self.db_conn = db_conn
        self.api_keys = {
            "hunter": os.getenv("HUNTER_API_KEY"),
            "clearbit": os.getenv("CLEARBIT_API_KEY")
        }

    async def enrich(self, lead: dict) -> dict:
        """
        Lance le pipeline d'enrichissement waterfall.
        """
        enriched = lead.copy()
        domain = self._extract_domain(lead.get("contact_website", lead.get("source_url", "")))
        
        if not domain and not lead.get("company_name"):
            LOG.warning(f"Lead {lead.get('id')} has no domain/company name, skipping waterfall.")
            return enriched

        for source in self.SOURCES_PRIORITY:
            try:
                LOG.info(f"Enriching lead {lead.get('id')} via {source}...")
                result = await self.query_source(source, enriched, domain)
                
                if result and result.get("enrichment_confidence", 0) > 0.6:
                    enriched = self.merge(enriched, result)
                    enriched["enrichment_source"] = source
                    enriched["enriched_at"] = datetime.now().isoformat()
                    
                    # Waterfall stop if we have enough data (email + company data)
                    if enriched.get("contact_email") and enriched.get("company_size"):
                        LOG.info(f"Waterfall stop reached via {source}")
                        break
            except Exception as e:
                LOG.error(f"Error enriching from {source}: {e}")
                continue
        
        return enriched
    
    async def query_source(self, source: str, lead: dict, domain: str) -> Optional[dict]:
        """Route vers le bon connecteur de source."""
        if source == "local_cache":
            return await self._local_cache_lookup(lead, domain)
        elif source == "hunter_io":
            return await self._hunter_lookup(domain)
        elif source == "clearbit_reveal":
            return await self._clearbit_lookup(domain or lead.get("company_name"))
        elif source == "linkedin_public":
            return await self._linkedin_lookup(lead.get("company_name"), lead.get("name"))
        elif source == "whois_lookup":
            return await self._whois_lookup(domain)
        return None

    def merge(self, base: dict, enrichment: dict) -> dict:
        """Fusion non-destructive : ne pas écraser les données existantes."""
        for key, value in enrichment.items():
            if value and (key not in base or not base[key]):
                base[key] = value
        return base

    # --- CONNECTEURS (IMPLÉMENTATIONS RÉELLES OU SIMULÉES) ---

    async def _local_cache_lookup(self, lead: dict, domain: str) -> Optional[dict]:
        """Simulation de recherche locale (en prod : SELECT * FROM leads WHERE website LIKE %domain%)"""
        # Placeholder pour l'instant
        return None

    async def _hunter_lookup(self, domain: str) -> Optional[dict]:
        """
        Appel API Hunter.io (Domain Search).
        """
        if not self.api_keys["hunter"] or not domain:
            return None
            
        try:
            import httpx
            url = f"https://api.hunter.io/v2/domain-search?domain={domain}&api_key={self.api_keys['hunter']}"
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json().get("data", {})
                    emails = data.get("emails", [])
                    if emails:
                        top_email = emails[0].get("value")
                        confidence = emails[0].get("confidence", 0) / 100.0
                        return {
                            "contact_email": top_email,
                            "email_verified": emails[0].get("verification", {}).get("status") == "deliverable",
                            "enrichment_confidence": confidence,
                            "company_name": data.get("organization"),
                            "industry": data.get("industry")
                        }
        except Exception as e:
            LOG.error(f"Hunter.io API call failed: {e}")
            
        return None

    async def _clearbit_lookup(self, query: str) -> Optional[dict]:
        """
        Appel API Clearbit Reveal (Firmographics).
        """
        if not self.api_keys["clearbit"]:
            # Simulation
            return {
                "company_size": "large",
                "industry": "technology",
                "annual_revenue_estimate": "$10B+",
                "enrichment_confidence": 0.8
            }
        return None

    async def _linkedin_lookup(self, company: str, person: str) -> Optional[dict]:
        """
        Scraping public ou recherche LinkedIn (Simulé).
        """
        if person and company:
            return {
                "job_title": "Executive",
                "seniority_level": "VP",
                "enrichment_confidence": 0.7
            }
        return None

    async def _whois_lookup(self, domain: str) -> Optional[dict]:
        if not domain: return None
        return {
            "funding_stage": "established",
            "enrichment_confidence": 0.5
        }

    def _extract_domain(self, url: str) -> str:
        if not url: return ""
        try:
            domain = url.split("//")[-1].split("/")[0]
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except:
            return ""

# Schéma Apollo-Grade pour référence
ENRICHMENT_SCHEMA = {
    "contact_name": None,
    "job_title": None,
    "seniority_level": None,    # C-level/VP/Manager/IC
    "email_verified": False,
    "annual_revenue_estimate": None,
    "funding_stage": None,      # seed/seriesA/etc
    "tech_stack": None,         # JSON string
    "hiring_signals": None,     # JSON string
    "enrichment_source": None,
    "enrichment_confidence": 0.0,
    "enriched_at": None
}
