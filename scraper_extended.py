"""
scraper_extended.py — Sources puissantes pour leads B2B
"""
import requests, time, random, re
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def scrape_producthunt_rss() -> list:
    """Product Hunt RSS — produits du jour."""
    leads = []
    try:
        r = requests.get("https://www.producthunt.com/feed", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(r.text, "xml")
        for item in soup.find_all("item")[:15]:
            title = item.find("title")
            desc  = item.find("description")
            link  = item.find("link")
            if title:
                leads.append({
                    "name": title.text.strip()[:120],
                    "description": (desc.text if desc else "")[:200],
                    "source": "producthunt",
                    "need": "growth",
                    "url": link.text if link else ""
                })
    except Exception as e:
        print(f"[ProductHunt RSS] {e}")
    return leads

def scrape_github_trending() -> list:
    """GitHub Trending — devs actifs qui construisent des projets."""
    leads = []
    try:
        r = requests.get("https://github.com/trending?since=daily", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        repos = soup.select("article.Box-row")[:15]
        for repo in repos:
            h2 = repo.find("h2")
            desc = repo.find("p")
            if h2:
                name = h2.get_text(strip=True).replace("\n","").replace(" ","")
                description = desc.get_text(strip=True) if desc else ""
                leads.append({
                    "name": f"{name} — {description}"[:120] if description else name[:120],
                    "source": "github_trending",
                    "need": "automation",
                    "url": f"https://github.com/{name}"
                })
    except Exception as e:
        print(f"[GitHub Trending] {e}")
    return leads

def scrape_hn_who_is_hiring() -> list:
    """HN 'Who is Hiring' — entreprises qui recrutent = budget disponible."""
    leads = []
    try:
        # Chercher le thread mensuel
        search_url = "https://hn.algolia.com/api/v1/search?query=Ask+HN+Who+is+hiring&tags=story&hitsPerPage=1"
        r = requests.get(search_url, timeout=10)
        data = r.json()
        if data.get("hits"):
            story_id = data["hits"][0]["objectID"]
            comments_url = f"https://hn.algolia.com/api/v1/items/{story_id}"
            r2 = requests.get(comments_url, timeout=10)
            story = r2.json()
            children = story.get("children", [])[:20]
            for c in children:
                text = c.get("text", "")
                if text and len(text) > 50:
                    clean = BeautifulSoup(text, "html.parser").get_text()[:150]
                    leads.append({
                        "name": clean.strip(),
                        "source": "hn_hiring",
                        "need": "automation",
                        "budget": "high"
                    })
    except Exception as e:
        print(f"[HN Hiring] {e}")
    return leads

def scrape_reddit_business() -> list:
    """Reddit — subreddits business ciblés."""
    leads = []
    subs = ["SaaS", "entrepreneur", "startups", "growmybusiness", "digital_marketing"]
    for sub in subs[:3]:
        try:
            url = f"https://www.reddit.com/r/{sub}/new.json?limit=10"
            r = requests.get(url, headers={"User-Agent":"LeadScoringPro/1.0"}, timeout=10)
            posts = r.json().get("data",{}).get("children",[])
            for p in posts:
                d = p["data"]
                if len(d.get("title","")) > 15:
                    leads.append({
                        "name": d["title"][:120],
                        "source": f"reddit_{sub.lower()}",
                        "need": "marketing",
                        "url": f"https://reddit.com{d.get('permalink','')}"
                    })
            time.sleep(random.uniform(1,2))
        except Exception as e:
            print(f"[Reddit/{sub}] {e}")
    return leads

def scrape_betalist() -> list:
    """BetaList — startups en cours de lancement, cherchent early adopters."""
    leads = []
    try:
        r = requests.get("https://betalist.com/", headers=HEADERS, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")
        for item in soup.select(".startup-name, .startup_name, h2, h3")[:15]:
            text = item.get_text(strip=True)
            if 5 < len(text) < 100:
                leads.append({
                    "name": text[:120],
                    "source": "betalist",
                    "need": "growth",
                    "urgency": "high"
                })
    except Exception as e:
        print(f"[BetaList] {e}")
    return leads

def scrape_crunchbase_recent() -> list:
    """Crunchbase nouvelles levées de fonds (données publiques)."""
    leads = []
    try:
        r = requests.get(
            "https://www.crunchbase.com/discover/funding-rounds",
            headers=HEADERS, timeout=10
        )
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup.find_all(["h3","h4"])[:20]:
            text = tag.get_text(strip=True)
            if 5 < len(text) < 100:
                leads.append({
                    "name": f"[Funded] {text[:100]}",
                    "source": "crunchbase",
                    "need": "automation",
                    "budget": "high",
                    "urgency": "high"
                })
    except Exception as e:
        print(f"[Crunchbase] {e}")
    return leads

def get_all_extended_leads(sources: list = None) -> list:
    """Lance tous les scrapers et retourne les leads dédoublonnés."""
    if sources is None:
        sources = ["producthunt","github","hn_hiring","reddit","betalist"]

    all_leads = []
    scraper_map = {
        "producthunt": scrape_producthunt_rss,
        "github":      scrape_github_trending,
        "hn_hiring":   scrape_hn_who_is_hiring,
        "reddit":      scrape_reddit_business,
        "betalist":    scrape_betalist,
        "crunchbase":  scrape_crunchbase_recent,
    }

    for source in sources:
        fn = scraper_map.get(source)
        if fn:
            print(f"  → Scraping {source}...")
            leads = fn()
            all_leads.extend(leads)
            time.sleep(random.uniform(1, 2))

    # Dédoublonnage
    seen = set()
    unique = []
    for l in all_leads:
        key = l.get("name","").lower().strip()[:80]
        if key not in seen and len(key) > 5:
            seen.add(key)
            unique.append(l)

    print(f"  ✓ {len(unique)} leads uniques de {len(sources)} sources")
    return unique
