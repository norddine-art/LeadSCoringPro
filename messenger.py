"""
Expert Panel AI Messaging Pipeline
Gère la création de plusieurs variantes d'outreach et conserve le meilleur 
selon le score du comité d'experts IA.
"""
from expert_panel import evaluate_message
import logging

LOG = logging.getLogger("messenger")

def generate_variants(lead):
    name = lead.get("name", "your project")[:60]
    need = lead.get("need", "automation")
    company_size = lead.get("company_size", "medium")
    
    # Variante A : Direct / ROI Metrics (Specificity & Voice Match fort)
    var_a = f"Hi! I saw what you're doing with {name}. I built a system that helps companies your size increase {need} efficiency by 40%. Want to see how? What's your take?"
    
    # Variante B : Story / Douce (Voice Match personal framing)
    var_b = f"Hey. I found {name} today. I remember when I built my first {need} tool... it was tough. I have a 3-step playbook that saves 10 hours a week for founders. Open to a chat?"
    
    # Variante C : Slop IA (Clichés B2B - Sera rejetée ou mal notée)
    var_c = f"Greetings. I'm excited to share a holistic solution for {name}. In order to leverage maximum synergy in {need}, we utilize cutting-edge AI. This is a game-changer."

    # Variante D : Agressive / Contrarian (Hook fort)
    var_d = f"Most people do {need} wrong. They use outdated tools. I built a modern workflow for {name} that generates $10k+ in pipeline. What did I miss?"
    
    return [
        {"name": "A_Direct", "text": var_a},
        {"name": "B_Story", "text": var_b},
        {"name": "C_AISlop", "text": var_c},
        {"name": "D_Contrarian", "text": var_d}
    ]

def generate_message(lead):
    variants = generate_variants(lead)
    
    best_variant = None
    best_score = -1
    best_eval = {}
    
    # 1. Le Panel d'Expert juge chaque variante
    for v in variants:
        evaluation = evaluate_message(v["text"])
        
        # 2. On garde la meilleure
        if evaluation["score"] > best_score:
            best_score = evaluation["score"]
            best_variant = v
            best_eval = evaluation
            
    # LOG.info(f"Expert Panel Winner: {best_variant['name']} avec {best_score}/100")
    
    # On assigne non seulement le texte, mais aussi l'évaluation pour le debug
    lead["message"] = best_variant["text"]
    lead["expert_score"] = best_score
    lead["expert_variant"] = best_variant["name"]
    lead["expert_issues"] = best_eval["issues"]
    
    return lead

def add_messages(leads):
    for idx, lead in enumerate(leads):
        leads[idx] = generate_message(lead)
    return leads
