"""
Expert Panel AI (Content Quality Scorer)
Porté depuis ai-marketing-skills/content-ops/scripts/content-quality-scorer.py

Notes mathématiquement un message d'outreach sur plusieurs dimensions :
1. AI Slop : Pénalise les mots clichés ("synergy", "delve", "unlock")
2. Specificity : Récompense les chiffres exacts et les noms concrets
3. Voice Match : Récompense les phrases courtes et percutantes
"""

import re
import math

# Mots bannis (clichés IA B2B)
BANNED_WORDS = [
    "leverage", "synergy", "ecosystem", "holistic", "at the end of the day",
    "delve", "tapestry", "landscape", "multifaceted", "nuanced", "pivotal",
    "realm", "robust", "seamless", "testament", "transformative", "underscore",
    "utilize", "whilst", "keen", "embark", "comprehensive", "intricate",
    "innovative", "cutting-edge", "paradigm", "crucial", "enhance", 
    "I'm excited to share", "I think maybe", "dive into", "game-changer", "unlock"
]

AI_PATTERNS = [
    (r"pivotal moment|is a testament|stands as", "significance_inflation"),
    (r"boasts|vibrant|commitment to", "promotional_language"),
    (r"could potentially|might possibly|may perhaps", "excessive_hedging"),
    (r"stay tuned|exciting times ahead", "generic_conclusion"),
]

VOICE_MARKERS = [
    (r'\$[\d,]+[KkMmBb]?(?:\+)?', 2.0, "revenue_markers"),
    (r'\d+%', 1.5, "percentage_stats"),
    (r'\d+x', 1.5, "multiplier_stats"),
    (r'I (?:built|found|asked)', 2.0, "personal_framing"),
    (r'What\'s your take\?|open to a chat\?', 1.0, "engagement_cta"),
    (r'[.!?]\s+[A-Z][^.!?]{1,60}[.!?]', 0.5, "short_sentences"), # <~10 words
]

def score_slop_penalty(text):
    score = 100
    issues = []
    text_lower = text.lower()
    
    for word in BANNED_WORDS:
        if word.lower() in text_lower:
            score -= 15
            issues.append(f"Mot IA banni: '{word}'")
            
    for pattern, name in AI_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            score -= 10
            issues.append(f"Pattern IA détecté: {name}")
            
    # Corporate speak
    corporate = [r'in order to', r'we are pleased to', r'I wanted to reach out']
    for pattern in corporate:
        if re.search(pattern, text, re.IGNORECASE):
            score -= 15
            issues.append("Corporate speak (trop formel)")
            break
            
    return max(score, 0), issues

def score_specificity(text):
    score = 0
    # On cherche des nombres, des pourcentages, des dates
    numbers = re.findall(r'\d+', text)
    if numbers:
        score += min(len(numbers) * 10, 40)
        
    # On cherche des noms de boites typiques ou majuscules
    entities = re.findall(r'[A-Z][a-z]+ [A-Z][a-z]+', text)
    if entities:
        score += min(len(entities) * 5, 20)
        
    return min(score + 40, 100) # Base 40

def score_voice_similarity(text):
    score = 30 # Base
    matches = []
    for pattern, weight, category in VOICE_MARKERS:
        found = re.findall(pattern, text, re.IGNORECASE)
        if found:
            score += min(weight * len(found) * 15, 30)
            matches.append(category)
            
    # Bonus phrases courtes
    sentences = re.split(r'[.!?]+', text)
    short = [s for s in sentences if 3 <= len(s.split()) <= 12]
    if len(sentences) > 0:
        ratio = len(short) / len(sentences)
        score += ratio * 20
        
    return min(score, 100), matches

def evaluate_message(message_text):
    """
    Score global sur 100
    Weighting: Slop (50%), Voice (30%), Specificity (20%)
    """
    slop_score, slop_issues = score_slop_penalty(message_text)
    voice_score, voice_matches = score_voice_similarity(message_text)
    spec_score = score_specificity(message_text)
    
    total_score = (slop_score * 0.5) + (voice_score * 0.3) + (spec_score * 0.2)
    total_score = round(total_score, 1)
    
    return {
        "score": total_score,
        "slop_score": slop_score,
        "voice_score": round(voice_score, 1),
        "spec_score": round(spec_score, 1),
        "issues": slop_issues,
        "positive_signals": voice_matches
    }
