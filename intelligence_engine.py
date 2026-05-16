"""
intelligence_engine.py — LeadScoringPro 5-Layer Intelligence Engine v2

Pipeline séquentiel :
  Layer 1 → Lead Understanding (extraction heuristique)
  Layer 2 → Intent Detection (patterns multilingues FR+EN)
  Layer 3 → Business Evaluation (Budget + Urgence + Fit)
  Layer 4 → Final Scoring (pondéré + anti-biais)
  Layer 5 → Expert Panel (3 styles de messages)

Aucun appel API ici — 100% local.
L'augmentation IA (Grok) est gérée dans ai_analyzer.py.
"""

import uuid
import re
import logging
from datetime import datetime, timedelta

LOG = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 1 — LEAD UNDERSTANDING
# ═══════════════════════════════════════════════════════════════════════════════

INDUSTRY_MAP = {
    "ai_ml": ["ai", "gpt", "llm", "ml", "claude", "openai", "gemini", "mistral",
              "neural", "model", "deep learning", "machine learning", "intelligence artificielle",
              "apprentissage", "nlp", "computer vision"],
    "saas": ["saas", "platform", "dashboard", "subscription", "api", "software",
             "tool", "app", "logiciel", "plateforme", "outil", "abonnement"],
    "ecommerce": ["shop", "store", "ecommerce", "checkout", "dropship", "product",
                  "sell", "shopify", "boutique", "vente", "magasin", "produit"],
    "agency": ["agency", "freelance", "consultant", "client", "service", "design",
               "studio", "agence", "prestataire", "conseil", "consulting"],
    "fintech": ["fintech", "payment", "banking", "crypto", "blockchain", "wallet",
                "defi", "paiement", "banque", "finance"],
    "healthtech": ["health", "medical", "patient", "clinic", "pharma", "santé",
                   "médical", "clinique"],
    "edtech": ["education", "learning", "course", "student", "formation", "cours",
               "étudiant", "apprentissage", "e-learning"],
    "martech": ["marketing", "seo", "ads", "content", "social media", "analytics",
                "publicité", "référencement", "contenu"],
    "devtools": ["developer", "devops", "github", "ci/cd", "api", "sdk",
                 "développeur", "infrastructure", "cloud"],
    "hardware": ["antenna", "pcb", "raspberry", "arduino", "sensor", "drone",
                 "robot", "iot", "capteur"],
}

SIZE_KEYWORDS = {
    "solo": ["solo", "solopreneur", "one-man", "seul", "indépendant", "freelancer",
             "side project", "projet perso"],
    "small": ["startup", "indie", "bootstrapped", "petit", "petite équipe",
              "early-stage", "co-founder", "small team", "2-10"],
    "medium": ["growing", "series a", "scaling", "équipe", "team of", "11-50",
               "croissance", "scale-up"],
    "large": ["enterprise", "corporate", "fortune", "multinational", "50+",
              "grande entreprise", "international", "large team", "100+"],
}

NEED_PATTERNS = [
    (r"(?:need|looking for|cherche|besoin de|searching for|want)\s+(.{10,80})", "explicit_need"),
    (r"(?:struggling with|problème avec|issue with|challenge)\s+(.{10,80})", "pain_point"),
    (r"(?:trying to|essaie de|want to|souhaite)\s+(.{10,60})", "goal"),
]

CONTEXT_SIGNALS = {
    "funding": ["raised", "funding", "levée de fonds", "seed", "series", "investissement", "backed by"],
    "launch": ["just launched", "launching", "vient de lancer", "going live", "beta", "v1", "mvp"],
    "growth": ["growing", "scale", "croissance", "expansion", "hockey stick", "revenue"],
    "pivot": ["pivot", "changing direction", "new strategy", "repositioning"],
    "hiring": ["hiring", "recrute", "looking for team", "on embauche", "job opening"],
}


def extract_understanding(raw_text: str, source: str = "") -> dict:
    """Layer 1 — Extraction des faits bruts depuis le texte."""
    text_lower = raw_text.lower() if raw_text else ""

    # Industry
    industry_scores = {}
    for ind, keywords in INDUSTRY_MAP.items():
        industry_scores[ind] = sum(1 for k in keywords if k in text_lower)
    best_industry = max(industry_scores, key=industry_scores.get)
    industry = best_industry if industry_scores[best_industry] > 0 else None

    # Company size
    company_size = None
    for size, keywords in SIZE_KEYWORDS.items():
        if any(k in text_lower for k in keywords):
            company_size = size
            break
    if company_size is None:
        company_size = "unknown"

    # Need extraction
    need = None
    for pattern, _ in NEED_PATTERNS:
        m = re.search(pattern, raw_text, re.IGNORECASE)
        if m:
            need = m.group(1).strip()[:100]
            break

    # Problem extraction
    problem = None
    problem_patterns = [
        r"(?:problem|problème|issue|challenge|struggle|difficulté|bloqué|stuck)\s*(?:is|avec|with|:)?\s*(.{10,100})",
        r"(?:can't|cannot|impossible de|pas réussi à)\s+(.{10,80})",
    ]
    for pattern in problem_patterns:
        m = re.search(pattern, raw_text, re.IGNORECASE)
        if m:
            problem = m.group(1).strip()[:100]
            break

    # Context
    context_parts = []
    for ctx_type, keywords in CONTEXT_SIGNALS.items():
        if any(k in text_lower for k in keywords):
            context_parts.append(ctx_type)
    context = ", ".join(context_parts) if context_parts else None

    return {
        "industry": industry,
        "company_size": company_size,
        "need": need,
        "problem": problem,
        "context": context,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 2 — INTENT DETECTION (Multilingue FR + EN)
# ═══════════════════════════════════════════════════════════════════════════════

# Patterns normalisés — pas de regex naïf, on utilise des phrases complètes
STRONG_SIGNALS = [
    # EN
    "looking for", "need help", "hiring", "launch", "launched",
    "problem with", "budget available", "willing to pay", "urgent",
    "deadline", "asap", "need a solution", "decided to buy",
    "looking for vendor", "seeking a partner", "want to hire",
    "recommendations for", "alternative to", "best tool for",
    "investing in", "ready to invest",
    # FR
    "cherche", "recherche", "j'ai besoin", "besoin urgent",
    "on embauche", "recrute", "on vient de lancer", "lancement",
    "problème avec", "bloqué sur", "budget disponible",
    "prêt à payer", "urgent", "date limite", "besoin de solution",
    "cherche prestataire", "cherche un outil", "meilleur outil",
    "alternative à", "recommandation pour",
]

MEDIUM_SIGNALS = [
    # EN
    "exploring", "would be nice", "feedback", "thoughts",
    "anyone used", "has anyone tried", "considering",
    "how do you", "what do you think", "open to suggestions",
    "might need", "could use", "interested in",
    # FR
    "j'explore", "on réfléchit", "ça serait bien", "avis",
    "quelqu'un utilise", "on hésite", "on envisage",
    "qu'est-ce que vous pensez", "des suggestions",
    "ça m'intéresse", "potentiellement intéressé",
]

NEGATIVE_SIGNALS = [
    # EN
    "just sharing", "fyi", "for fun", "no budget",
    "bootstrap only", "not looking", "just curious",
    "sharing my experience", "not hiring", "no need",
    "free only", "not interested in buying",
    # FR
    "juste pour partager", "pas de budget", "pas en recherche",
    "juste curieux", "pour info", "pas besoin",
    "gratuit uniquement", "partage d'expérience",
]


def detect_intent(raw_text: str) -> dict:
    """Layer 2 — Détection multilingue d'intention d'achat."""
    text_lower = raw_text.lower() if raw_text else ""
    detected_signals = []

    # Scan des signaux forts (poids 3)
    for signal in STRONG_SIGNALS:
        if signal in text_lower:
            detected_signals.append({"signal": signal, "weight": 3})

    # Scan des signaux moyens (poids 1.5)
    for signal in MEDIUM_SIGNALS:
        if signal in text_lower:
            detected_signals.append({"signal": signal, "weight": 1.5})

    # Scan des signaux négatifs (poids -2)
    for signal in NEGATIVE_SIGNALS:
        if signal in text_lower:
            detected_signals.append({"signal": signal, "weight": -2})

    # Calcul du score
    intent_raw = sum(s["weight"] for s in detected_signals)
    intent_score = min(100, max(0, intent_raw * 10))

    # Intent level
    if intent_score > 70:
        intent_level = "high"
    elif intent_score >= 40:
        intent_level = "medium"
    else:
        intent_level = "low"

    return {
        "detected_signals": detected_signals,
        "intent_score": round(intent_score),
        "intent_level": intent_level,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 3 — BUSINESS EVALUATION
# ═══════════════════════════════════════════════════════════════════════════════

BUDGET_INDICATORS = {
    "explicit": ["budget", "willing to pay", "prêt à payer", "pricing", "quote",
                 "devis", "investment", "investissement"],
    "funded": ["funded", "raised", "series", "seed", "levée", "backed", "vc",
               "venture", "investors"],
    "established": ["established", "years in", "since 20", "depuis", "team of",
                    "employees", "employés", "revenue"],
    "early": ["startup", "early-stage", "mvp", "beta", "prototype", "just started",
              "vient de commencer"],
    "indie": ["freelancer", "solo", "independent", "indépendant", "bootstrapped",
              "side project"],
}

URGENCY_INDICATORS = {
    "immediate": ["asap", "urgent", "this week", "cette semaine", "tomorrow",
                  "demain", "deadline", "date limite", "right now", "maintenant"],
    "short": ["this month", "ce mois", "soon", "bientôt", "within weeks",
              "d'ici quelques semaines", "need it fast", "rapidement"],
    "ongoing": ["working on", "in progress", "en cours", "currently", "actuellement",
                "building", "developing"],
    "future": ["planning", "thinking about", "someday", "un jour", "eventually",
               "prochainement", "future"],
}


def evaluate_business(layer1: dict, user_pitch: str, raw_text: str = "") -> dict:
    """Layer 3 — Évaluation de la valeur commerciale du lead."""
    text_lower = raw_text.lower() if raw_text else ""

    # AXE 1: Budget (0-40)
    budget_score = 5  # default
    budget_estimate = None
    if any(k in text_lower for k in BUDGET_INDICATORS["explicit"]):
        budget_score = 40
        budget_estimate = "high"
    elif any(k in text_lower for k in BUDGET_INDICATORS["funded"]):
        budget_score = 35
        budget_estimate = "high"
    elif any(k in text_lower for k in BUDGET_INDICATORS["established"]):
        budget_score = 25
        budget_estimate = "medium"
    elif any(k in text_lower for k in BUDGET_INDICATORS["early"]):
        budget_score = 15
        budget_estimate = "low"
    elif any(k in text_lower for k in BUDGET_INDICATORS["indie"]):
        budget_score = 10
        budget_estimate = "low"

    # AXE 2: Urgence (0-35)
    urgency_score = 5  # default
    if any(k in text_lower for k in URGENCY_INDICATORS["immediate"]):
        urgency_score = 35
    elif any(k in text_lower for k in URGENCY_INDICATORS["short"]):
        urgency_score = 25
    elif any(k in text_lower for k in URGENCY_INDICATORS["ongoing"]):
        urgency_score = 15
    elif any(k in text_lower for k in URGENCY_INDICATORS["future"]):
        urgency_score = 5

    # AXE 3: Fit Commercial (0-25)
    fit_score = 0
    if user_pitch and layer1.get("need"):
        pitch_words = set(user_pitch.lower().split())
        need_words = set(layer1["need"].lower().split())
        # Mots en commun (hors stop words)
        stop_words = {"le", "la", "les", "de", "du", "des", "un", "une", "et",
                      "a", "the", "is", "in", "to", "for", "of", "and", "with",
                      "on", "at", "by", "an", "or", "en", "au", "aux", "sur"}
        pitch_clean = pitch_words - stop_words
        need_clean = need_words - stop_words
        if pitch_clean and need_clean:
            overlap = len(pitch_clean & need_clean)
            ratio = overlap / max(len(need_clean), 1)
            if ratio > 0.4:
                fit_score = 25
            elif ratio > 0.2:
                fit_score = 15
            elif overlap > 0:
                fit_score = 8
    elif user_pitch:
        # Si pas de need explicite, on regarde dans le raw_text
        pitch_words = set(user_pitch.lower().split()) - {"le", "la", "de", "the", "a", "is"}
        matches = sum(1 for w in pitch_words if w in text_lower and len(w) > 3)
        if matches >= 3:
            fit_score = 15
        elif matches >= 1:
            fit_score = 8

    business_score = budget_score + urgency_score + fit_score

    return {
        "budget_score": budget_score,
        "urgency_score": urgency_score,
        "fit_score": fit_score,
        "business_score": min(100, business_score),
        "budget_estimate": budget_estimate,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 4 — FINAL SCORING
# ═══════════════════════════════════════════════════════════════════════════════

SOURCE_TRUST = {
    "producthunt": 90, "betalist": 85, "hn_hiring": 85,
    "hackernews": 80, "indiehackers": 75,
    "wamda": 70, "maddyness": 70, "sifted": 70,
    "github_trending": 65, "github": 65,
    "reddit_SaaS": 60, "reddit_entrepreneur": 60, "reddit_startups": 60,
}


def _compute_source_score(source: str, source_date: str = None) -> int:
    """Calcule le score source basé sur la fraîcheur et la fiabilité."""
    # Fiabilité de la source
    trust = SOURCE_TRUST.get(source, 50)

    # Fraîcheur (si date fournie)
    freshness = 100
    if source_date:
        try:
            dt = datetime.strptime(source_date, "%Y-%m-%d")
            age = (datetime.now() - dt).days
            if age <= 1:
                freshness = 100
            elif age <= 7:
                freshness = 75
            elif age <= 30:
                freshness = 50
            else:
                freshness = 25
        except ValueError:
            freshness = 75  # Date inconnue, score neutre

    # Moyenne pondérée : 60% trust + 40% freshness
    return round(trust * 0.6 + freshness * 0.4)


def compute_final_score(intent_score: int, business_score: int,
                        ml_score: float, source: str,
                        source_date: str = None,
                        detected_signals: list = None) -> dict:
    """Layer 4 — Score final pondéré avec anti-biais."""

    source_score = _compute_source_score(source, source_date)

    raw_score = round(
        (intent_score * 0.40) +
        (business_score * 0.30) +
        (ml_score * 0.20) +
        (source_score * 0.10)
    )

    # RÈGLE ANTI-BIAIS : score > 80 interdit sans >= 2 signaux forts
    strong_count = 0
    if detected_signals:
        strong_count = sum(1 for s in detected_signals if s["weight"] >= 3)
    if raw_score > 80 and strong_count < 2:
        raw_score = 80

    final_score = min(100, max(0, raw_score))

    # Priority
    if final_score >= 75:
        priority = "HIGH"
    elif final_score >= 45:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    # Confidence
    if strong_count >= 3:
        confidence = "high"
    elif strong_count >= 1:
        confidence = "medium"
    else:
        confidence = "low"

    # Explainability (max 120 chars)
    explanation = _generate_explanation(
        final_score, priority, intent_score, business_score, strong_count, confidence
    )

    return {
        "final_score": final_score,
        "priority": priority,
        "score_explanation": explanation,
        "confidence": confidence,
        "score_breakdown": {
            "intent": round(intent_score * 0.40),
            "business": round(business_score * 0.30),
            "ml": round(ml_score * 0.20),
            "source": round(source_score * 0.10),
        },
    }


def _generate_explanation(score, priority, intent, biz, strong_count, confidence):
    """Génère une phrase humaine expliquant le score (max 120 chars)."""
    if score >= 75:
        if strong_count >= 3:
            return f"Score élevé : {strong_count} signaux d'achat forts + business évalué à {biz}/100."
        return f"Score élevé : intent fort ({intent}/100) + potentiel business détecté."
    elif score >= 45:
        if intent > biz:
            return f"Score moyen : intention détectée ({intent}/100) mais valeur business incertaine."
        return f"Score moyen : potentiel commercial mais intention d'achat à confirmer."
    else:
        if confidence == "low":
            return "Score faible : texte ambigu, aucun signal d'achat détecté."
        return "Score faible : post informatif sans intention d'achat réelle."


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 5 — EXPERT PANEL (Messages)
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_verbatim(raw_text: str, max_len: int = 60) -> str:
    """Extrait un morceau significatif du texte brut pour le citer dans les messages."""
    if not raw_text:
        return ""
    # Chercher une phrase courte significative
    sentences = re.split(r'[.!?\n]+', raw_text)
    for s in sentences:
        s = s.strip()
        if 15 < len(s) < max_len and not s.lower().startswith(("http", "www", "#")):
            return s
    # Fallback: prendre les premiers mots
    words = raw_text.split()[:10]
    return " ".join(words)


def generate_expert_messages(lead_data: dict, user_pitch: str) -> dict:
    """Layer 5 — Génère 3 messages d'outreach personnalisés (local, sans IA)."""

    final_score = lead_data.get("final_score", 0)
    if final_score < 45:
        return {
            "direct": None,
            "storytelling": None,
            "solution_based": None,
            "recommended_style": None,
        }

    name = lead_data.get("name", "")
    need = lead_data.get("need", "")
    problem = lead_data.get("problem", "")
    industry = lead_data.get("industry", "votre secteur")
    verbatim = _extract_verbatim(lead_data.get("raw_text", ""))
    intent_level = lead_data.get("intent_level", "medium")

    # Contexte du pitch
    pitch_short = user_pitch[:100] if user_pitch else "notre solution"
    topic = need or problem or "votre projet"

    # ── STYLE 1 — DIRECT ──
    direct = (
        f"Bonjour,\n\n"
        f"J'ai vu votre message : \"{verbatim}\". "
        f"C'est exactement le type de situation où {pitch_short} peut faire la différence.\n\n"
        f"En quelques mots : on aide les acteurs {industry} à résoudre ce genre de problème "
        f"de manière rapide et mesurable.\n\n"
        f"Est-ce que ça vaudrait le coup d'échanger 15 min cette semaine ?"
    )

    # ── STYLE 2 — STORYTELLING ──
    storytelling = (
        f"Bonjour,\n\n"
        f"Un de nos clients dans le {industry} avait exactement le même défi : \"{topic}\". "
        f"En 3 semaines, on a mis en place {pitch_short} et les résultats ont parlé d'eux-mêmes.\n\n"
        f"Votre post m'a interpellé (\"{verbatim}\") — je me suis dit que notre approche "
        f"pourrait vous intéresser.\n\n"
        f"Seriez-vous ouvert à un échange rapide ?"
    )

    # ── STYLE 3 — SOLUTION-BASED ──
    solution_based = (
        f"Bonjour,\n\n"
        f"En lisant votre message sur {topic}, une approche qui fonctionne bien "
        f"dans le {industry} : commencer par automatiser la partie la plus chronophage "
        f"du processus.\n\n"
        f"C'est exactement ce que fait {pitch_short}. "
        f"Je peux vous partager un mini-audit gratuit de votre situation si ça vous intéresse.\n\n"
        f"Qu'en pensez-vous ?"
    )

    # Recommandation
    if intent_level == "high":
        recommended = "direct"
    elif intent_level == "low":
        recommended = "storytelling"
    else:
        recommended = "solution_based"

    return {
        "direct": direct,
        "storytelling": storytelling,
        "solution_based": solution_based,
        "recommended_style": recommended,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATEUR PRINCIPAL
# ═══════════════════════════════════════════════════════════════════════════════

def process_lead(raw_text: str, source: str, source_date: str = None,
                 user_pitch: str = "", ml_score: float = 50.0,
                 lead_name: str = "") -> dict:
    """
    Orchestre les 5 layers séquentiellement.
    Retourne le JSON complet conforme au schéma Intelligence Engine v2.
    """
    lead_id = uuid.uuid4().hex[:8]
    processed_at = datetime.now().isoformat()

    # Layer 1
    layer1 = extract_understanding(raw_text, source)

    # Layer 2
    layer2 = detect_intent(raw_text)

    # Layer 3
    layer3 = evaluate_business(layer1, user_pitch, raw_text)

    # Layer 4
    layer4 = compute_final_score(
        intent_score=layer2["intent_score"],
        business_score=layer3["business_score"],
        ml_score=ml_score,
        source=source,
        source_date=source_date,
        detected_signals=layer2["detected_signals"],
    )

    # Construire les données pour le Layer 5
    lead_data = {
        "name": lead_name,
        "raw_text": raw_text,
        "final_score": layer4["final_score"],
        "intent_level": layer2["intent_level"],
        **layer1,
    }

    # Layer 5
    layer5 = generate_expert_messages(lead_data, user_pitch)

    # Assemblage final
    return {
        "lead_id": lead_id,
        "processed_at": processed_at,
        "layer1_understanding": layer1,
        "layer2_intent": layer2,
        "layer3_business": layer3,
        "layer4_scoring": layer4,
        "layer5_messages": layer5,
        # Champs plats pour sauvegarde DB directe
        "score": layer4["final_score"],
        "priority": layer4["priority"].lower(),
        "intent_score": layer2["intent_score"],
        "intent_level": layer2["intent_level"],
        "business_score": layer3["business_score"],
        "fit_score": layer3["fit_score"],
        "confidence": layer4["confidence"],
        "score_explanation": layer4["score_explanation"],
        "detected_signals": layer2["detected_signals"],
        "messages_direct": layer5["direct"],
        "messages_storytelling": layer5["storytelling"],
        "messages_solution": layer5["solution_based"],
        "recommended_style": layer5["recommended_style"],
        "relevance_reason": layer4["score_explanation"],
        "buying_intent": layer2["intent_level"],
        "estimated_budget": layer3.get("budget_estimate", "low"),
        "industry": layer1.get("industry"),
    }
