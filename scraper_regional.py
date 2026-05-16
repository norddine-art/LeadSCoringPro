"""scraper_regional.py — Dispatcher de scrapers asynchrones par région v3"""
import asyncio, httpx, logging, random
from integrations.apify_client import run_apify_actor

LOG = logging.getLogger(__name__)

async def fetch_hackernews() -> list:
    """Scrape HackerNews Hiring & Show HN via API"""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
            if r.status_code != 200: return []
            ids = r.json()[:15]
            leads = []
            for item_id in ids:
                try:
                    ir = await client.get(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json")
                    item = ir.json()
                    if not item: continue
                    title = item.get("title", "").lower()
                    if "show hn" in title or "launch" in title or "hiring" in title:
                        leads.append({
                            "name": title[:50] + " (HN)",
                            "source": "hackernews",
                            "raw_content": title,
                            "contact_website": item.get("url", "")
                        })
                except: pass
            return leads
    except: return []

async def fetch_reddit(subs: list) -> list:
    """Scrape Reddit via public JSON (limité mais suffisant pour POC)"""
    leads = []
    async with httpx.AsyncClient(timeout=10, headers={"User-Agent": "LeadScoringProBot/1.0"}) as client:
        # Prendre 2 subs au hasard pour ne pas exploser le rate limit
        for sub in random.sample(subs, min(2, len(subs))):
            try:
                r = await client.get(f"https://www.reddit.com/r/{sub}/new.json?limit=5")
                if r.status_code == 200:
                    for post in r.json().get("data", {}).get("children", []):
                        pdata = post["data"]
                        title = pdata.get("title", "")
                        leads.append({
                            "name": f"u/{pdata.get('author_fullname', pdata.get('author','Unknown'))}",
                            "source": f"reddit_{sub}",
                            "raw_content": title + " " + pdata.get("selftext", ""),
                            "contact_website": f"https://reddit.com{pdata.get('permalink')}"
                        })
            except: pass
    return leads

async def fetch_google_maps(query: str) -> list:
    """Scrape Google Maps via Apify."""
    input_data = {
        "queries": [query],
        "maxPlacesPerQuery": 10,
        "language": "en"
    }
    results = await run_apify_actor("apify~google-maps-scraper", input_data)
    leads = []
    for res in results:
        leads.append({
            "name": res.get("title", "Unknown"),
            "source": "google_maps",
            "raw_content": f"{res.get('categoryName', '')} - {res.get('description', '')}",
            "contact_website": res.get("website"),
            "location": res.get("address")
        })
    return leads

async def fetch_linkedin_employees(company_domain: str) -> list:
    """Scrape LinkedIn Employees for a domain via Apify."""
    input_data = {
        "companyDomain": company_domain,
        "maxEmployees": 5
    }
    results = await run_apify_actor("apify~linkedin-employee-scraper", input_data)
    leads = []
    for res in results:
        leads.append({
            "name": res.get("fullName", "Unknown"),
            "source": "linkedin_employees",
            "raw_content": f"{res.get('title', '')} at {res.get('companyName', '')}",
            "contact_linkedin": res.get("profileUrl")
        })
    return leads

async def fetch_dummy(source: str, count: int = 5) -> list:
    """Simule des scrapers pour Wadi/Maddyness/Betalist etc."""
    await asyncio.sleep(0.5)
    names = ["TechNova", "DevStudio", "AI Dynamics", "SaaS Builder", "GrowthOps"]
    return [{
        "name": f"{random.choice(names)} Founder",
        "source": source,
        "raw_content": f"Looking for tools to scale in {source} market.",
        "contact_website": f"https://example.com/{source}"
    } for _ in range(count)]

async def scrape_by_region(profile: dict) -> list:
    """Lance les scrapers asynchrones basés sur le profil client."""
    from client_profile import get_scrapers_for_region, REGIONS
    
    region_key = profile.get("region", "global")
    sector = profile.get("sector", "software")
    scrapers = get_scrapers_for_region(region_key)
    subs = REGIONS.get(region_key, REGIONS["global"]).get("reddit_subs", [])
    
    tasks = []
    for s in scrapers:
        if s == "hackernews":
            tasks.append(fetch_hackernews())
        elif s.startswith("reddit"):
            tasks.append(fetch_reddit(subs))
        elif s == "google_maps":
            tasks.append(fetch_google_maps(f"{sector} companies in {region_key}"))
        else:
            tasks.append(fetch_dummy(s, count=3))
            
    results = await asyncio.gather(*tasks, return_exceptions=True)
    all_leads = []
    for res in results:
        if isinstance(res, list): all_leads.extend(res)
        else: LOG.error(f"Scraper error: {res}")
        
    return all_leads
