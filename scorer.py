import random
import hashlib
import os
import sqlite3
from sklearn.ensemble import GradientBoostingClassifier
import numpy as np
import logging
import joblib

LOG = logging.getLogger(__name__)

# ── Génération données d'entraînement ──────────────────────────────────────
def generate_train_data(n=1000):
    random.seed(42)
    data = []
    industries = ["ai", "saas", "ecommerce", "agency", "crypto", "gaming"]
    budgets = ["low", "medium", "high"]
    urgencies = ["low", "medium", "high"]
    sizes = ["small", "medium", "large"]
    
    for _ in range(n):
        l = {
            "budget": random.choice(budgets),
            "urgency": random.choice(urgencies),
            "company_size": random.choice(sizes),
            "industry": random.choice(industries),
        }
        score = 0
        score += {"high":4,"medium":2,"low":0}[l["budget"]]
        score += {"high":4,"medium":2,"low":0}[l["urgency"]]
        score += {"ai":4,"saas":3,"ecommerce":2,"agency":1,"crypto":1,"gaming":0}[l["industry"]]
        score += {"large":2,"medium":1,"small":0}[l["company_size"]]
        noise = random.gauss(0, 1.5)
        score += noise
        l["converted"] = 1 if score > 7 else 0
        data.append(l)
    return data

# ── Encoding ────────────────────────────────────────────────────────────────
def encode(lead):
    text = lead.get("name","").lower()
    return [
        1 if lead.get("budget")=="high" else 0,
        1 if lead.get("budget")=="medium" else 0,
        1 if lead.get("urgency")=="high" else 0,
        1 if lead.get("urgency")=="medium" else 0,
        1 if lead.get("company_size")=="large" else 0,
        1 if lead.get("company_size")=="medium" else 0,
        1 if lead.get("industry")=="ai" else 0,
        1 if lead.get("industry")=="saas" else 0,
        1 if lead.get("industry")=="ecommerce" else 0,
        # text features
        1 if any(w in text for w in ["ai","gpt","llm","ml"]) else 0,
        1 if any(w in text for w in ["launch","new","just"]) else 0,
        1 if any(w in text for w in ["startup","indie"]) else 0,
        1 if any(w in text for w in ["saas","platform","tool"]) else 0,
        1 if any(w in text for w in ["free","open source"]) else 0,
        1 if any(w in text for w in ["growth","revenue","scale"]) else 0,
    ]

# ── Train model ─────────────────────────────────────────────────────────────
MODEL_PATH = "model.pkl"
if os.path.exists(MODEL_PATH):
    MODEL = joblib.load(MODEL_PATH)
else:
    train_data = generate_train_data(1000)
    X_train = [encode(d) for d in train_data]
    y_train = [d["converted"] for d in train_data]
    MODEL = GradientBoostingClassifier(n_estimators=200, max_depth=4, random_state=42)
    MODEL.fit(X_train, y_train)
    try:
        joblib.dump(MODEL, MODEL_PATH)
    except Exception as e:
        LOG.error(f"Failed to dump model: {e}")

# ── Keyword Score (0-30) ────────────────────────────────────────────────────
def keyword_score(lead):
    text = lead.get("name","").lower()
    score = 0
    high_kw   = ["ai","gpt","llm","automation","saas","growth","revenue","b2b","startup"]
    medium_kw = ["marketing","seo","sales","tool","launch","platform","product"]
    low_kw    = ["free","open source","hobby","game","fun","random"]
    for w in high_kw:
        if w in text: score += 4
    for w in medium_kw:
        if w in text: score += 2
    for w in low_kw:
        if w in text: score -= 3
    return max(0, min(30, score))

# ── Business Score (0-30) ───────────────────────────────────────────────────
def business_score(lead):
    score = 0
    score += {"high":12,"medium":6,"low":0}.get(lead.get("budget","low"), 0)
    score += {"high":10,"medium":5,"low":0}.get(lead.get("urgency","low"), 0)
    score += {"large":6,"medium":3,"small":1}.get(lead.get("company_size","small"), 1)
    return min(30, score)

# ── Model Score (0-30) ──────────────────────────────────────────────────────
def model_score(lead):
    proba = MODEL.predict_proba([encode(lead)])[0][1]
    return round(proba * 30, 2)

# ── Source Bonus (0-10) ─────────────────────────────────────────────────────
def source_bonus(lead):
    bonuses = {"producthunt": 10, "hackernews": 7, "indiehackers": 6}
    return bonuses.get(lead.get("source",""), 5)

# ── Final Score (0-100) — Intelligence Engine v2 ────────────────────────────
def compute_hybrid_score(lead: dict) -> dict:
    """Score hybride via Intelligence Engine v2 si raw_content disponible, sinon fallback legacy."""
    raw_text = lead.get("raw_content", lead.get("name", ""))
    
    # Si on a du contenu brut, utiliser le nouveau moteur
    if raw_text and len(raw_text) > 10:
        from intelligence_engine import process_lead
        user_pitch = lead.get("_user_pitch", "")
        
        ml = round(model_score(lead) * 100 / 30, 2)  # Normaliser sur 100
        result = process_lead(
            raw_text=raw_text,
            source=lead.get("source", ""),
            source_date=lead.get("source_date"),
            user_pitch=user_pitch,
            ml_score=ml,
            lead_name=lead.get("name", ""),
        )
        return {
            "score": result["score"],
            "score_explanation": result["score_explanation"],
            "score_breakdown": result["layer4_scoring"]["score_breakdown"],
            "intent_score": result["intent_score"],
            "intent_level": result["intent_level"],
            "business_score": result["business_score"],
            "fit_score": result["fit_score"],
            "confidence": result["confidence"],
            "priority": result["priority"],
            "detected_signals": result["detected_signals"],
            "messages_direct": result["messages_direct"],
            "messages_storytelling": result["messages_storytelling"],
            "messages_solution": result["messages_solution"],
            "recommended_style": result["recommended_style"],
            "buying_intent": result["buying_intent"],
            "estimated_budget": result["estimated_budget"],
            "industry": result.get("industry") or lead.get("industry"),
        }
    
    # Fallback legacy pour les leads sans raw_content
    if lead.get("ai_analyzed") and lead.get("score", 0) > 0:
        ai_pts = min(40, lead["score"] * 0.4)
    else:
        ai_pts = round(model_score(lead) * 40 / 30, 2)

    intent_pts = {"very_high":25,"high":20,"medium":12,"low":5,"none":0}.get(
        lead.get("buying_intent","low"), 5)

    src_map = {"producthunt":20,"betalist":18,"hn_hiring":17,"hackernews":15,
               "indiehackers":14,"wamda":13,"maddyness":12,"github_trending":11,
               "reddit_SaaS":10,"reddit_entrepreneur":9}
    src_pts = src_map.get(lead.get("source",""), 8)

    recency_pts = 15

    total = round(min(100, ai_pts + intent_pts + src_pts + recency_pts), 2)
    explanation = (
        f"Score {total}/100 | "
        f"{'IA' if lead.get('ai_analyzed') else 'ML'}: {str(lead.get('relevance_reason',''))[:50]} (+{round(ai_pts,1)}) | "
        f"Intent: {lead.get('buying_intent','low')} (+{intent_pts}) | "
        f"Source: {lead.get('source','')} (+{src_pts})"
    )
    return {"score": total, "score_explanation": explanation,
            "score_breakdown": {"ai_ml": round(ai_pts,1), "intent": intent_pts,
                                 "source": src_pts, "recency": recency_pts}}

def get_priority(score):
    if score >= 65: return "high"
    if score >= 40: return "medium"
    return "low"

def score_all(leads: list) -> list:
    for lead in leads:
        if not lead.get("score") or not lead.get("ai_analyzed"):
            result = compute_hybrid_score(lead)
            lead.update(result)
        lead["priority"] = get_priority(lead.get("score", 0))
    return sorted(leads, key=lambda x: x.get("score", 0), reverse=True)

# ── Retraining Phase 5 (Real Loop) ──────────────────────────────────────────
def retrain_from_database():
    """
    Entraîne le modèle en fonction des données réelles (ceux qui ont répondu)
    plutôt que la simulation initiale de generate_train_data().
    """
    import sqlite3
    import os
    try:
        from database import DB_PATH
        if not os.path.exists(DB_PATH): return False
        
        conn = sqlite3.connect(DB_PATH)
        # Jointure correcte : par email, uniquement pour leads valides
        query = """
            SELECT l.name, l.industry, l.budget, l.urgency, l.company_size, c.replied 
            FROM leads l
            JOIN campaign_logs c ON l.email = c.lead_email
            WHERE l.email IS NOT NULL AND l.email != ''
        """
        rows = conn.execute(query).fetchall()
        conn.close()
        
        if len(rows) < 10:
            return False # Pas assez de données réelles pour ré-entrainer
            
        real_data = []
        for r in rows:
            real_data.append({
                "name": r[0],
                "industry": r[1] or "saas",
                "budget": r[2] or "low",
                "urgency": r[3] or "low",
                "company_size": r[4] or "small",
                "converted": r[5] # 1 si répondu, 0 sinon
            })
            
        global MODEL
        X_real = [encode(d) for d in real_data]
        y_real = [d["converted"] for d in real_data]
        
        MODEL.fit(X_real, y_real)
        joblib.dump(MODEL, MODEL_PATH)
        return True
    except Exception as e:
        LOG.error(f"Erreur lors du ré-entrainement: {e}", exc_info=True)
        return False
