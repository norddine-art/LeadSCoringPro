"""client_profile.py — Profil de vente sectoriel + régional du client SaaS"""
import sqlite3, json
from database import DB_PATH

REGIONS = {
    "arab_world": {
        "label": "Monde Arabe (MENA)",
        "languages": ["ar", "fr", "en"],
        "scrapers": ["wamda", "bayt", "reddit_arab", "twitter_ar", "hackernews", "producthunt"],
        "reddit_subs": ["arabs", "saudiarabia", "dubai", "morocco", "algeria", "egypt", "lebanon"],
        "twitter_tags": ["startup_arab", "riyadh_tech", "techmaroc", "algerie_startup"]
    },
    "europe": {
        "label": "Europe",
        "languages": ["fr", "en", "de", "es", "it"],
        "scrapers": ["maddyness", "sifted", "reddit_eu", "hackernews", "producthunt", "indiehackers"],
        "reddit_subs": ["france", "germany", "europe", "startups", "entrepreneur"],
        "twitter_tags": ["FrenchTech", "startupDE", "EUstartups"]
    },
    "usa_canada": {
        "label": "USA / Canada",
        "languages": ["en"],
        "scrapers": ["hackernews", "producthunt", "indiehackers", "hn_hiring", "betalist", "github"],
        "reddit_subs": ["entrepreneur", "SaaS", "startups", "indiehackers", "smallbusiness"],
        "twitter_tags": ["YCombinator", "buildinpublic", "indiehackers"]
    },
    "asia_pacific": {
        "label": "Asie-Pacifique",
        "languages": ["en", "hi", "id"],
        "scrapers": ["e27", "techinasia", "inc42", "hackernews", "producthunt"],
        "reddit_subs": ["india", "singapore", "indonesia", "Philippines", "startups"],
        "twitter_tags": ["IndiaStartup", "SEAtech", "IndiaBuilds"]
    },
    "africa": {
        "label": "Afrique subsaharienne",
        "languages": ["en", "fr"],
        "scrapers": ["disrupt_africa", "afridigest", "hackernews", "producthunt"],
        "reddit_subs": ["Nigeria", "Kenya", "africa", "entrepreneur"],
        "twitter_tags": ["AfricanStartups", "TechAfrica", "NairobTech"]
    },
    "global": {
        "label": "Monde entier",
        "languages": ["en"],
        "scrapers": ["hackernews", "producthunt", "github", "reddit_multi", "indiehackers", "substack"],
        "reddit_subs": ["entrepreneur", "SaaS", "startups", "indiehackers", "growmybusiness"],
        "twitter_tags": ["startup", "saas", "buildinpublic", "indiehackers"]
    }
}

TARGET_TYPES = {
    "b2c_young":    "Particuliers 18-35 ans, étudiants, gamers, digital natives",
    "b2c_general":  "Grand public tous âges, besoins généraux",
    "b2b_startup":  "Startups early-stage, fondateurs solo, bootstrapped",
    "b2b_sme":      "PME 5-100 employés, directeurs, managers, décideurs",
    "b2b_enterprise":"Grandes entreprises 100+ employés, C-level, VP",
    "agencies":     "Agences marketing, dev, design, SEO, consulting",
    "freelancers":  "Freelancers, consultants indépendants, solopreneurs",
    "ecommerce":    "Boutiques en ligne, dropshippers, DTC brands"
}

def save_client_profile(user_id: int, profile: dict) -> bool:
    allowed = ["sector", "region", "target_type", "budget_range", "pitch",
               "daily_lead_limit", "language_preference", "exclude_keywords"]
    clean = {k: str(v)[:500] for k, v in profile.items() if k in allowed and v}
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE users SET client_profile_json=? WHERE id=?",
                 (json.dumps(clean, ensure_ascii=True), user_id))
    conn.commit(); conn.close()
    return True

def get_client_profile(user_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT client_profile_json FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    if row and row[0]:
        try: return json.loads(row[0])
        except: pass
    return {}

def get_scrapers_for_region(region: str) -> list:
    return REGIONS.get(region, REGIONS["global"])["scrapers"]
