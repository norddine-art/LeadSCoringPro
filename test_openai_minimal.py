"""test_openai_minimal.py — Test direct de l'API OpenAI"""
import asyncio, os, json
import httpx
from dotenv import load_dotenv

load_dotenv()

async def test_openai():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY missing")
        return
        
    print(f"Testing key: {api_key[:10]}...")
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "Say hello."},
            {"role": "user", "content": "Hi"}
        ],
        "max_tokens": 10
    }
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            r = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            if r.status_code == 200:
                print("OK! Response:")
                print(r.json()["choices"][0]["message"]["content"])
            else:
                print(f"Error: {r.status_code} - {r.text}")
        except Exception as e:
            print(f"Request failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_openai())
