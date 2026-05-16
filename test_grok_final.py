"""test_grok_final.py — Test de la connexion Grok Unofficial"""
import asyncio, os, json
from dotenv import load_dotenv
from integrations.grok_client import call_grok_unofficial

load_dotenv()

async def test_grok():
    print("--- Test Grok Unofficial ---")
    token = os.environ.get("GROK_AUTH_TOKEN")
    if not token:
        print("Error: GROK_AUTH_TOKEN missing in .env")
        return
        
    print(f"Token: {token[:10]}...")
    
    # Note: L'endpoint et la structure de l'API web de X peuvent changer.
    # On teste ici si l'appel retourne une erreur 401/403 ou un contenu.
    res = await call_grok_unofficial(
        prompt="Tell me one reason why AI lead scoring is useful.",
        system="You are a helpful B2B sales assistant."
    )
    
    if "error" in res:
        print(f"Error: {res['error']}")
        if "403" in res["error"] or "401" in res["error"]:
            print("Action: Votre auth_token est probablement expiré ou invalide.")
    else:
        print("OK! Grok Response:")
        print(res.get("text"))

if __name__ == "__main__":
    asyncio.run(test_grok())
