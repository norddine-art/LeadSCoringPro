"""enricher.py — Enrichissement heuristique des leads v3"""
import hashlib
import logging
import asyncio
from integrations.apify_client import enrich_tech_stack

LOG = logging.getLogger(__name__)

# Mapping mots-clés → industrie
INDUSTRY_MAP = {
    "ai": ["ai", "gpt", "llm", "ml", "claude", "openai", "gemini", "mistral", "neural", "model"],
    "ecommerce": ["shop", "store", "ecommerce", "checkout", "dropship", "product", "sell", "shopify"],
    "saas": ["saas", "platform", "dashboard", "subscription", "api", "software", "tool", "app"],
    "agency": ["agency", "freelance", "consultant", "client", "service", "design", "studio"],
    "crypto": ["crypto", "blockchain", "web3", "nft", "defi", "token", "wallet"],
    "gaming": ["game", "gaming", "player", "level", "unity", "steam"],
    "news": ["nytimes", "bbc", "reuters", "wsj", "techcrunch", "verge", "wired"],
    "hardware": ["antenna", "pcb", "raspberry", "arduino", "sensor", "drone", "robot"],
}

BUDGET_HIGH = ["ai", "gpt", "saas", "platform", "enterprise", "b2b", "revenue", "funding", "million"]
BUDGET_LOW = ["free", "open source", "opensource", "hobby", "personal", "student"]

URGENCY_HIGH = ["launch", "launched", "new", "today", "just", "now", "announce", "release", "live"]
URGENCY_MED = ["update", "improve", "looking for", "seeking", "hiring", "need"]

# Heuristique d'intention d'achat v3 (5 niveaux)
INTENT_SIGNALS = {
    "very_high": ["hiring for", "urgent", "budget available", "decided to buy", "looking for vendor"],
    "high": ["seeking", "recommendations", "alternative to", "best tool for", "investing in"],
    "medium": ["how to", "problem with", "comparison", "scaling", "help needed"],
    "low": ["just launched", "check out", "my project", "feedback on"],
    "none": ["free", "hobby", "random", "cool"]
}

def detect_industry(text):
    text_lower = str(text).lower()
    scores = {}
    for industry, keywords in INDUSTRY_MAP.items():
        scores[industry] = sum(1 for k in keywords if k in text_lower)
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "unknown"

def detect_budget(text):
    text_lower = str(text).lower()
    if any(w in text_lower for w in BUDGET_HIGH): return "high"
    if any(w in text_lower for w in BUDGET_LOW): return "low"
    return "medium"

def detect_urgency(text):
    text_lower = str(text).lower()
    if any(w in text_lower for w in URGENCY_HIGH): return "high"
    if any(w in text_lower for w in URGENCY_MED): return "medium"
    return "low"

def detect_company_size(text):
    text_lower = str(text).lower()
    if any(w in text_lower for w in ["startup", "indie", "solo", "bootstrapped", "side project"]):
        return "small"
    if any(w in text_lower for w in ["enterprise", "corporate", "scale", "team", "company"]):
        return "large"
    return "medium"

def detect_buying_intent(text, source=""):
    """Détecte l'intention d'achat sur 5 niveaux (very_high, high, medium, low, none)."""
    text_lower = str(text).lower()
    
    # Bonus par source
    source_bonus = 0
    if "hiring" in str(source).lower() or "betalist" in str(source).lower():
        source_bonus = 1
        
    for level, keywords in INTENT_SIGNALS.items():
        if any(w in text_lower for w in keywords):
            return level
            
    # Fallback par défaut selon la source
    if source_bonus > 0: return "high"
    return "low"

async def enrich_lead(lead):
    """Enrichit un lead avec des heuristiques et des APIs externes (BuiltWith)."""
    content = lead.get("raw_content", lead.get("name", ""))
    source = lead.get("source", "")
    website = lead.get("contact_website")
    
    lead["industry"] = detect_industry(content)
    lead["budget"] = detect_budget(content)
    lead["urgency"] = detect_urgency(content)
    lead["company_size"] = detect_company_size(content)
    lead["buying_intent"] = detect_buying_intent(content, source)
    
    # Enrichissement externe (BuiltWith)
    if website:
        try:
            domain = website.split("//")[-1].split("/")[0]
            if domain:
                tech_stack = await enrich_tech_stack(domain)
                lead["tech_stack"] = ",".join([t.get("name", "") for t in tech_stack])[:500]
                # Bonus score si utilisation d'outils B2B (Stripe, HubSpot, etc.)
                if any(t.get("name") in ["Stripe", "HubSpot", "Salesforce", "Shopify"] for t in tech_stack):
                    lead["score"] = lead.get("score", 0) + 10
        except Exception as e:
            LOG.warning(f"BuiltWith enrichment failed for {website}: {e}")

    # need par défaut si vide
    if not lead.get("need"):
        lead["need"] = "automation"
    
    return lead

async def enrich_all(leads):
    """Enrichit un lot de leads de manière asynchrone."""
    tasks = [enrich_lead(l) for l in leads]
    return await asyncio.gather(*tasks)
