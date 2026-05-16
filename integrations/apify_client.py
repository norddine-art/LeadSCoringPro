"""apify_client.py — Wrapper universel pour les Actors Apify"""
import os, httpx, asyncio, logging
from dotenv import load_dotenv

load_dotenv()
LOG = logging.getLogger(__name__)

APIFY_TOKEN = os.environ.get("APIFY_TOKEN", "")

async def run_apify_actor(actor_id: str, input_data: dict, wait_secs: int = 60):
    """Lance un acteur Apify et attend les résultats."""
    if not APIFY_TOKEN:
        LOG.warning(f"APIFY_TOKEN missing. Skipping actor {actor_id}")
        return []

    async with httpx.AsyncClient(timeout=wait_secs + 10) as client:
        try:
            # 1. Lancer l'acteur
            url = f"https://api.apify.com/v2/acts/{actor_id}/runs?token={APIFY_TOKEN}"
            r = await client.post(url, json=input_data)
            if r.status_code not in [200, 201]:
                LOG.error(f"Apify launch failed: {r.text}")
                return []
            
            run_data = r.json().get("data", {})
            run_id = run_data.get("id")
            dataset_id = run_data.get("defaultDatasetId")
            
            LOG.info(f"Actor {actor_id} started. RunID: {run_id}")

            # 2. Attendre la fin (simple polling pour MVP, ou callback si pro)
            # Pour un SaaS synchrone, on attend un peu
            for _ in range(wait_secs // 5):
                status_r = await client.get(f"https://api.apify.com/v2/actor-runs/{run_id}?token={APIFY_TOKEN}")
                status = status_r.json().get("data", {}).get("status")
                if status == "SUCCEEDED":
                    break
                if status in ["FAILED", "ABORTED", "TIMED-OUT"]:
                    LOG.error(f"Actor {actor_id} failed with status: {status}")
                    return []
                await asyncio.sleep(5)
            
            # 3. Récupérer les résultats du dataset
            results_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={APIFY_TOKEN}"
            results_r = await client.get(results_url)
            return results_r.json()

        except Exception as e:
            LOG.error(f"Apify request error: {e}")
            return []

async def get_website_markdown(url: str):
    """Convertit un site web en Markdown pour analyse IA."""
    # Utilise 'apify/website-content-crawler' ou similaire
    input_data = {
        "startUrls": [{"url": url}],
        "maxPagesPerCrawl": 1,
        "contentTypes": ["TEXT"],
        "proxyConfiguration": {"useApifyProxy": True}
    }
    results = await run_apify_actor("apify~website-content-crawler", input_data)
    if results:
        return results[0].get("markdown") or results[0].get("text", "")
    return ""

async def enrich_tech_stack(domain: str):
    """Récupère la stack technique via BuiltWith."""
    # Note: BuiltWith a souvent son propre acteur ou API
    input_data = {"domain": domain}
    results = await run_apify_actor("j_p/builtwith-lookup", input_data)
    if results:
        return results[0].get("technologies", [])
    return []
