"""
ai_analyzer.py — Système Hybride (Local Engine + Expert Sales AI)
"""
import os, json, sqlite3, logging, asyncio, re
from datetime import datetime
from database import DB_PATH
from client_profile import get_client_profile
from intelligence_engine import process_lead
from integrations.free_ai_client import call_free_ai

LOG = logging.getLogger(__name__)

EXPERT_SALES_PROMPT = """Analyse le texte suivant comme un expert en prospection B2B et en vente SaaS.
Ton objectif est de comprendre le contexte du prospect et d’évaluer son potentiel commercial réel.

---
## 🔍 Analyse demandée
1. Pain Point (0-10)
* Est-ce que le prospect exprime un problème réel ?
* Est-ce un besoin concret ou vague ?

2. Urgence (0-10)
* Le besoin est-il immédiat ou futur ?

3. Maturité Business (0-10)
* Le prospect semble-t-il sérieux (startup, entreprise, freelance structuré) ?
* A-t-il probablement un budget ?

4. Clarté du besoin (0-10)
* Le problème est-il clairement exprimé ?

5. Intent d’achat (0-10)
* Est-ce qu’il cherche activement une solution ?

---
## 🧠 Score Global
Donne un score final de 0 à 100 basé sur :
* la combinaison des facteurs ci-dessus
* la qualité globale du lead

---
## 📊 Explication
Explique en 2-3 phrases pourquoi ce lead est :
* 🔥 High potential
* 🙂 Medium
* 👋 Low

---
## 📬 Action
Si le score > 70 :
* Génère un message court et personnalisé pour contacter ce lead
Sinon :
* Explique pourquoi il ne vaut pas la peine d’être contacté

---
## ⚠️ Important
* Sois réaliste (pas optimiste)
* Ne surévalue pas les leads
* Pense comme un sales expert, pas comme un modèle IA
"""

def log_ai_usage(user_id: int, model: str, t_in: int, t_out: int, op: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO ai_usage_logs (user_id, model, tokens_input, tokens_output, cost_usd, operation, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (user_id, model, t_in, t_out, 0, op, datetime.now().isoformat()))
    conn.commit()
    conn.close()

async def analyze_lead_intent(lead: dict, user_id: int) -> dict:
    """Analyse un lead en mode Hybride : Moteur Local + Prompt Expert Sales."""
    profile = get_client_profile(user_id)
    user_pitch = profile.get("pitch", profile.get("sector", ""))
    
    # 1. Analyse locale (Faits & Détection de base)
    raw_text = lead.get("raw_content", lead.get("name", ""))
    source = lead.get("source", "")
    source_date = lead.get("source_date", datetime.now().strftime("%Y-%m-%d"))

    local_result = process_lead(
        raw_text=raw_text, source=source, source_date=source_date,
        user_pitch=user_pitch, ml_score=50.0, lead_name=lead.get("name", "")
    )

    # 2. Analyse Experte I.A. (Si intérêt minimum)
    if local_result["score"] >= 20:
        try:
            ai_expert = await _ai_expert_analysis(raw_text, profile)
            if ai_expert:
                # Calcul Hybride : 40% Local + 60% Expert AI
                ai_score = ai_expert.get("score_global", 0)
                hybrid_score = round((local_result["score"] * 0.4) + (ai_score * 0.6))
                
                local_result["score"] = hybrid_score
                local_result["ai_analyzed"] = 1
                local_result["relevance_reason"] = ai_expert.get("explication", local_result["score_explanation"])
                local_result["ai_expert_data"] = ai_expert # Stocker les 5 critères
                
                # Récupérer l'action (message)
                if ai_score > 70:
                    local_result["personalized_message"] = ai_expert.get("action")
                else:
                    local_result["not_qualified_reason"] = ai_expert.get("action")

                log_ai_usage(user_id, "openai-expert", 0, 0, "hybrid_analysis")
        except Exception as e:
            LOG.warning(f"Hybrid AI analysis failed: {e}")

    return local_result

async def _ai_expert_analysis(lead_text: str, profile: dict) -> dict:
    """Appelle l'IA avec le prompt Expert Sales."""
    system_prompt = EXPERT_SALES_PROMPT + "\n\nRéponds EXCLUSIVEMENT en JSON sans markdown avec ce format :\n" \
                    "{ \"pain_point\": <int>, \"urgency\": <int>, \"maturity\": <int>, \"clarity\": <int>, " \
                    "\"intent\": <int>, \"score_global\": <int>, \"explication\": \"...\", \"action\": \"...\" }"

    user_content = f"CONTEXTE VENDEUR: {json.dumps(profile)}\n\nLEAD_TEXT: {lead_text}"

    res = await call_free_ai(user_content, system=system_prompt, model="openai")
    if "error" in res: return None

    try:
        text = res.get("text", "")
        # Extraction robuste du JSON
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception as e:
        LOG.error(f"Failed to parse Expert AI JSON: {e}")
    return None

async def generate_personalized_email(lead: dict, user_id_or_profile) -> dict:
    """Génère l'email en utilisant le message d'action de l'expert AI."""
    # Priorité au message généré par l'Expert AI (Score > 70)
    ai_message = lead.get("personalized_message")
    if ai_message:
        return {
            "email_subject": f"Question pour {lead.get('name', 'vous')}",
            "email_body": ai_message,
            "email_approved": 0,
            "email_edited": 0,
        }
    
    # Fallback sur le moteur local (Layer 5)
    style = lead.get("recommended_style", "direct")
    body = lead.get(f"messages_{style}")
    if not body:
        body = f"Bonjour,\n\nJ'ai vu votre intérêt pour {lead.get('industry', 'votre secteur')}. On devrait en discuter !"

    return {
        "email_subject": "Suite à votre post",
        "email_body": body,
        "email_approved": 0,
        "email_edited": 0,
    }

async def batch_analyze_leads(leads: list, user_id: int):
    results = []
    for lead in leads:
        try:
            intent_data = await analyze_lead_intent(lead, user_id)
            lead.update(intent_data)
            if lead.get("score", 0) >= 30:
                email_data = await generate_personalized_email(lead, user_id)
                if email_data: lead.update(email_data)
            results.append(lead)
            await asyncio.sleep(1.5) # Protection rate-limit
        except Exception as e:
            LOG.error(f"Lead analysis failed: {e}")
            results.append(lead)
    return results

