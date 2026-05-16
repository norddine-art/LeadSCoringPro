"""
Scraper Reddit — trouve des leads dans les subreddits business/SaaS.
Utilise l'API publique Reddit (sans clé API).
"""
import requests
import time
import random

HEADERS = {"User-Agent": "LeadScoringPro/1.0 (research bot)"}

SUBREDDITS = [
    "SaaS", "entrepreneur", "startups", "indiehackers",
    "marketing", "smallbusiness", "growmybusiness"
]

def scrape_subreddit(subreddit: str, limit: int = 10) -> list:
    leads = []
    try:
        url = f"https://www.reddit.com/r/{subreddit}/new.json?limit={limit}"
        r = requests.get(url, headers=HEADERS, timeout=10)
        data = r.json()
        posts = data.get("data", {}).get("children", [])
        
        for post in posts:
            p = post["data"]
            title = p.get("title", "")
            selftext = p.get("selftext", "")[:200]
            score = p.get("score", 0)
            author = p.get("author", "")
            
            if len(title) > 10 and score >= 0:
                leads.append({
                    "name": title[:120],
                    "description": selftext,
                    "source": f"reddit_{subreddit.lower()}",
                    "need": "marketing",
                    "author": author,
                    "url": f"https://reddit.com{p.get('permalink','')}"
                })
    except Exception as e:
        print(f"[Reddit/{subreddit}] Error: {e}")
    return leads

def get_reddit_leads(max_per_sub: int = 8) -> list:
    all_leads = []
    for sub in SUBREDDITS[:4]:  # 4 subreddits max pour éviter le rate limit
        leads = scrape_subreddit(sub, max_per_sub)
        all_leads.extend(leads)
        time.sleep(random.uniform(1.5, 2.5))  # respecter Reddit
    
    # Dédoublonnage
    seen = set()
    unique = []
    for l in all_leads:
        key = l["name"].lower().strip()
        if key not in seen:
            seen.add(key)
            unique.append(l)
    
    print(f"  ✓ Reddit: {len(unique)} leads uniques")
    return unique
