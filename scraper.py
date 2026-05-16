#!/usr/bin/env python3
import requests
import re
import logging

LOG = logging.getLogger(__name__)

class AutonomousScraper:
    """
    Scraper autonome (Alternative gratuite à Apollo.io).
    Utilise l'API HackerNews pour trouver des projets et deviner les emails (Pattern B2B OSINT).
    """
    
    def __init__(self):
        self.hn_api = "https://hacker-news.firebaseio.com/v0/"
        
    def _extract_domain(self, url):
        if not url: return None
        domain = re.sub(r"https?://", "", url)
        domain = domain.split('/')[0]
        domain = domain.replace("www.", "")
        return domain

    def scrape_real_leads(self, limit=10):
        LOG.info("Scraping HackerNews API...")
        leads = []
        try:
            # 1. Fetch top stories
            top_ids = requests.get(f"{self.hn_api}topstories.json").json()
            
            # 2. Extract specific project data
            for item_id in top_ids[:limit*2]:
                if len(leads) >= limit: break
                    
                item = requests.get(f"{self.hn_api}item/{item_id}.json").json()
                if not item or 'url' not in item: continue
                
                title = item.get('title', '')
                url = item.get('url', '')
                domain = self._extract_domain(url)
                
                # Ignorer les gros sites grand public
                if any(x in domain for x in ["github.com", "nytimes", "wsj", "youtube", "twitter"]):
                    continue
                    
                # B2B OSINT Hack : Deviner le mail du fondateur
                email = f"founder@{domain}"
                
                # Assignation heuristique d'industrie basée sur le titre
                industry = "saas"
                if "AI" in title or "intelligence" in title.lower(): industry = "ai"
                elif "shop" in title.lower() or "store" in title.lower(): industry = "ecommerce"
                elif "crypto" in title.lower() or "web3" in title.lower(): industry = "crypto"

                leads.append({
                    "name": title[:40], # Nom du projet/Headline
                    "email": email,
                    "company": domain,
                    "source": "hackernews_api",
                    "industry": industry,
                    "budget": "medium", 
                    "urgency": "high" if "Launch" in title or "Show HN" in title else "medium",
                    "company_size": "small",
                    "need": "growth"
                })
                
            LOG.info(f"Trouvé {len(leads)} projets/leads.")
            return leads
            
        except Exception as e:
            LOG.error(f"Erreur Scraping: {e}", exc_info=True)
            return []

def get_all_leads(limit=10):
    s = AutonomousScraper()
    return s.scrape_real_leads(limit)

if __name__ == "__main__":
    for l in get_all_leads(5):
        print(l)
