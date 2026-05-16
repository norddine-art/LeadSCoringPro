"""test_apify.py — Vérification de la clé Apify"""
import asyncio, os
from dotenv import load_dotenv
from integrations.apify_client import run_apify_actor

load_dotenv()

async def test_key():
    token = os.environ.get("APIFY_TOKEN")
    print(f"Testing Apify Token: {token[:10]}...")
    
    # Test léger : On essaie juste de lancer un acteur très court ou de faire une requête simple
    # Ici, on va juste valider que le client peut contacter l'API.
    import httpx
    async with httpx.AsyncClient() as client:
        r = await client.get(f"https://api.apify.com/v2/users/me?token={token}")
        if r.status_code == 200:
            data = r.json().get("data", {})
            print(f"OK! User: {data.get('username')}")
        else:
            print(f"Error: {r.text}")

if __name__ == "__main__":
    asyncio.run(test_key())
