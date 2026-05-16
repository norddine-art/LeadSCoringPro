import json
import re
import logging
from datetime import datetime
from typing import Dict, List, Any

LOG = logging.getLogger(__name__)

class ApolloGradeScoringEngine:
    """
    Scoring hybride : Rules + ML + Context (Apollo-Style)
    Distribution des poids :
    - Intent Signals  : 40%
    - Business Value  : 30% (Firmographic + Demographic + Behavioral)
    - ML Predictor    : 20%
    - Source Quality  : 10%
    """
    
    def calculate(
        self, 
        lead: Dict[str, Any],
        user_pitch: str = "",
        ml_score: float = 50.0
    ) -> Dict[str, Any]:
        """Calcul complet du score Apollo-Grade."""
        
        # 1. FIRMOGRAPHIC SCORE (0-100)
        firmographic = self.score_firmographic(lead)
        
        # 2. DEMOGRAPHIC SCORE (0-100)
        demographic = self.score_demographic(lead)
        
        # 3. INTENT SCORE (0-100)
        intent_res = self.score_intent(lead.get("raw_content", lead.get("message", "")), lead)
        intent_score = intent_res["score"]
        
        # 4. BEHAVIORAL SCORE (0-100) - Initialement neutre avant tracking
        behavioral = lead.get("behavioral_score", 0.0)
        
        # 5. TEMPORAL / SOURCE SCORE (0-100)
        source_score = self.calculate_source_score(lead.get("source"), lead.get("created_at"))
        
        # Combine Firmographic + Demographic + Behavioral into Business Score (30% weight total)
        business_score_combined = (firmographic * 0.40) + (demographic * 0.40) + (behavioral * 0.20)
        
        # FINAL HYBRID CALCULATION
        final_score = round(
            (intent_score * 0.40) +
            (business_score_combined * 0.30) +
            (ml_score * 0.20) +
            (source_score * 0.10)
        )
        
        final_score = max(0, min(100, final_score))
        
        # RATING & PRIORITY
        rating, priority = self._get_rating_and_priority(final_score)
        
        # Explainability
        factors = self._get_contributing_factors(intent_res, firmographic, demographic, behavioral)
        
        return {
            "final_score": final_score,
            "rating": rating,
            "priority": priority,
            "score_breakdown": {
                "intent_score": intent_score,
                "business_score": round(business_score_combined),
                "ml_score": round(ml_score),
                "source_score": round(source_score),
                "firmographic": firmographic,
                "demographic": demographic
            },
            "contributing_factors": factors,
            "score_explanation": self._generate_explanation(factors, final_score),
            "confidence": "high" if intent_res["strong_count"] >= 2 else "medium"
        }

    def score_firmographic(self, lead: dict) -> float:
        score = 20 # Base line
        
        # Industrie Fit
        industry = lead.get("industry", "").lower()
        if industry in ["ai", "saas", "tech", "software"]: score += 30
        elif industry in ["ecommerce", "agency", "marketing"]: score += 15
        
        # Taille entreprise
        size = lead.get("company_size", "unknown").lower()
        size_map = {"large": 40, "medium": 30, "small": 15, "solo": 5}
        score += size_map.get(size, 0)
        
        # Funding stage
        funding = lead.get("funding_stage", "").lower()
        if funding in ["series_a", "series_b", "growth"]: score += 20
        elif funding in ["seed", "angel", "bootstrapped"]: score += 10
        
        return min(100, score)

    def score_demographic(self, lead: dict) -> float:
        score = 10
        title = lead.get("job_title", "").lower()
        seniority = lead.get("seniority_level", "").lower()
        
        # Seniority bonus
        seniority_map = {"c-level": 60, "vp": 50, "director": 40, "manager": 25}
        score += seniority_map.get(seniority, 0)
        
        # Key roles
        if any(k in title for k in ["founder", "ceo", "owner", "partner"]): score += 30
        elif any(k in title for k in ["tech", "product", "sales", "revenue"]): score += 10
        
        return min(100, score)

    def score_intent(self, text: str, lead: dict) -> dict:
        if not text: return {"score": 0, "detected_signals": [], "strong_count": 0}
        
        STRONG_SIGNALS = {
            "looking for": 35, "need help": 30, "cherche": 30, "besoin": 30, "hiring": 25, 
            "urgent": 35, "budget": 30, "deadline": 25, "asap": 30
        }
        MEDIUM_SIGNALS = {
            "exploring": 15, "feedback": 10, "thoughts": 10, "considering": 15, "suggestion": 10
        }
        
        text_lower = text.lower()
        detected = []
        raw_score = 0
        strong_count = 0
        
        for signal, weight in STRONG_SIGNALS.items():
            if signal in text_lower:
                detected.append({"signal": signal, "weight": weight, "type": "strong"})
                raw_score += weight
                strong_count += 1
        
        for signal, weight in MEDIUM_SIGNALS.items():
            if signal in text_lower:
                detected.append({"signal": signal, "weight": weight, "type": "medium"})
                raw_score += weight
                
        return {
            "score": min(100, raw_score),
            "detected_signals": detected,
            "strong_count": strong_count
        }

    def calculate_source_score(self, source: str, created_at: str) -> float:
        trust_map = {
            "producthunt": 90, "hackernews": 85, "indiehackers": 80, 
            "linkedin": 95, "reddit": 60, "manual": 100
        }
        score = trust_map.get(str(source).lower(), 50)
        
        # Freshness bonus
        if created_at:
            try:
                dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                age_days = (datetime.now() - dt).days
                if age_days < 1: score += 10
                elif age_days > 30: score -= 20
            except: pass
            
        return max(0, min(100, score))

    def _get_rating_and_priority(self, score: int):
        if score >= 80: return "Excellent", "HIGH"
        if score >= 60: return "Good", "MEDIUM"
        if score >= 40: return "Fair", "LOW"
        return "Not a fit", "SKIP"

    def _get_contributing_factors(self, intent, firmographic, demographic, behavioral) -> list:
        factors = []
        if intent["score"] > 50:
            factors.append({"name": "Strong Intent", "description": f"Detected {len(intent['detected_signals'])} engagement signals."})
        if firmographic > 60:
            factors.append({"name": "Company Fit", "description": "High alignment with target industry and size."})
        if demographic > 60:
            factors.append({"name": "Persona Match", "description": "Decision-maker profile detected."})
        return factors[:3]

    def _generate_explanation(self, factors: list, score: int) -> str:
        if not factors: return "Lead generic with low priority intent."
        f_names = [f["name"] for f in factors]
        return f"Lead scored {score}/100 mainly due to: {', '.join(f_names)}."
