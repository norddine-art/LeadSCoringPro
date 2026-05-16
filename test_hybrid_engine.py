
import asyncio
import json
import os
from ai_analyzer import analyze_lead_intent

async def test_hybrid():
    print("--- Test du Système Hybride LeadScoringPro v3 ---")
    
    # Simuler un lead typique
    test_lead = {
        "name": "Jean Dupont",
        "raw_content": "I am looking for a lead scoring solution for my marketing agency. Our current manual process is too slow and we are losing deals. Budget is around $300/mo. Need it integrated by next week.",
        "source": "hackernews",
        "source_date": "2026-04-12"
    }
    
    # ID utilisateur (doit exister dans la DB locale pour le profil)
    # On va tricher un peu et simuler un profil si besoin, 
    # mais le script get_client_profile cherche dans la DB.
    # Assurez-vous d'avoir un utilisateur avec ID=1
    user_id = 1 
    
    try:
        print("Analyse en cours (Hybride)...")
        result = await analyze_lead_intent(test_lead, user_id)
        
        print("\n=== RESULTATS ===")
        print(f"Score Final: {result['score']}/100")
        print(f"Priorite: {result['priority']}")
        
        # Affichage avec encodage safe pour Windows
        explanation = result.get('relevance_reason', '')
        print(f"Explication IA Expert: {explanation.encode('ascii', 'ignore').decode()}")
        
        if "ai_expert_data" in result:
            data = result["ai_expert_data"]
            print("\n--- Details de l'Expert ---")
            print(f"Pain Point: {data.get('pain_point')}/10")
            print(f"Urgence: {data.get('urgency')}/10")
            print(f"Maturite: {data.get('maturity')}/10")
            action = result.get('personalized_message') if result['score'] > 70 else result.get('not_qualified_reason')
            print(f"Action/Message: {action.encode('ascii', 'ignore').decode() if action else 'None'}")
        else:
            print("\n[!] L'IA n'a pas ete sollicitee (Score local trop bas).")

    except Exception as e:
        print(f"Erreur lors du test: {e}")

if __name__ == "__main__":
    asyncio.run(test_hybrid())
