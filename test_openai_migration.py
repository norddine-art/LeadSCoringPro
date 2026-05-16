"""test_openai_migration.py — Vérification de la migration vers OpenAI"""
import asyncio, os, json
from dotenv import load_dotenv
from ai_analyzer import analyze_lead_intent

load_dotenv()

async def test_openai():
    print("--- Test Migration OpenAI ---")
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        print("❌ OPENAI_API_KEY manquante dans le .env")
        return
        
    print(f"Clé détectée: {key[:10]}...")
    
    # Simuler un lead
    sample_lead = {
        "name": "Elon Musk",
        "source": "twitter",
        "raw_content": "Building rockets and AI for the future of humanity.",
        "industry": "space/ai",
        "contact_website": "https://x.ai"
    }
    
    # Simuler un ID utilisateur (par défaut 1 si la BD contient un utilisateur)
    user_id = 1 
    
    print("Analyse du lead en cours (GPT-4o-mini)...")
    try:
        # Note: Cela nécessite que user_id=1 existe dans la BD pour get_client_profile
        # Sinon on va mocker get_client_profile
        import ai_analyzer
        from client_profile import TARGET_TYPES
        
        # Mocking get_client_profile pour éviter les erreurs de DB si vide
        ai_analyzer.get_client_profile = lambda uid: {
            "sector": "AI Development Services",
            "target_persona": "Tech Visionaries",
            "usp": "Fastest AI infrastructure in the world",
            "language_preference": "en"
        }
        
        res = await analyze_lead_intent(sample_lead, user_id)
        
        if res.get("ai_analyzed"):
            print("OK! AI Results:")
            print(json.dumps(res, indent=2))
        else:
            print("Error: AI analysis failed.")
            
    except Exception as e:
        print(f"Error during test: {e}")

if __name__ == "__main__":
    asyncio.run(test_openai())
