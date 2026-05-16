"""free_ai_client.py — Intégration 100% Gratuite via Pollinations.ai (No API Key Required)"""
import httpx
import json
import logging
from typing import Optional

LOG = logging.getLogger(__name__)

async def call_free_ai(prompt: str, system: str = "", model: str = "openai") -> dict:
    """
    Appelle l'API publique text.pollinations.ai (Modèles supportés: 'openai', 'mistral', 'claude').
    Retourne la réponse au même format que l'ancien appel LLM.
    """
    url = "https://text.pollinations.ai/"
    
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    
    payload = {
        "messages": messages,
        "model": model,
        "jsonMode": True # Force si l'API le supporte, sinon manipulé en post-processing
    }
    
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            r = await client.post(url, json=payload, headers=headers)
            
            if r.status_code == 200:
                content = r.text
                return {
                    "text": content,
                    "usage": {"input_tokens": 0, "output_tokens": 0},
                    "model": model
                }
            else:
                LOG.error(f"Free API error: {r.status_code} - {r.text[:200]}")
                return {"error": f"HTTP {r.status_code}"}
    except Exception as e:
        LOG.error(f"Free API request failed: {e}")
        return {"error": str(e)}
