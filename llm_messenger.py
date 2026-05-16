"""
llm_messenger.py — Génération d'emails outreach via Free AI API (Pollinations.ai)
"""
import os
import json
import logging
from integrations.free_ai_client import call_free_ai

LOG = logging.getLogger(__name__)

async def generate_personalized_email(lead: dict, client_profile: dict) -> dict:
    """Génère un email ultra-personnalisé via l'API IA gratuite."""
    hook = lead.get("personalized_hook", "")
    lead_name = lead.get("name", "there")
    sector = client_profile.get("sector", "notre service")
    language = lead.get("language", "fr")
    reason = lead.get("relevance_reason", "")

    system_prompt = f"""Tu es un copywriter B2B d'élite. Secteur: {sector}. Langue: {language}.
Format JSON: {{"subject": "...", "body": "...", "ps": "..."}}"""

    user_content = f"Lead: {lead_name}\nAccroche: {hook}\nRaison: {reason}"

    try:
        res_data = await call_free_ai(user_content, system=system_prompt, model="openai")
        text = res_data.get("text", "")
        
        # Nettoyage JSON
        import re
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            res = json.loads(json_match.group())
            res["editable"] = True
            return res
    except Exception as e:
        LOG.error(f"[LLM Messenger] Error: {e}")
    
    return _fallback_personalized_email(lead, client_profile)

def _fallback_personalized_email(lead: dict, client_profile: dict) -> dict:
    """Email de secours."""
    name = lead.get("name", "valuable contact")
    hook = lead.get("personalized_hook", "votre travail récent")
    return {
        "subject": f"Question pour {name}",
        "body": f"Bonjour {name},\n\nJ'ai beaucoup apprécié {hook}.\n\nÊtes-vous disponible ?",
        "ps": "Cordialement.",
        "editable": True
    }

def add_llm_messages(leads: list, use_llm: bool = True) -> list:
    for lead in leads:
        lead["message"] = "Provider actif: FREE AI (Pollinations)"
    return leads
