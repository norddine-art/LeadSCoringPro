import json
from http.server import HTTPServer, BaseHTTPRequestHandler
import logging, asyncio
from urllib.parse import urlparse

from suppression import run_suppression_pipeline
from enricher import enrich_all
from scorer import score_all
from database import save_leads

LOG = logging.getLogger("webhook-server")

PAGE_INTENT_SCORES = {
    "pricing": 90, "plans": 90, "contact": 85, "demo": 85,
    "get-started": 85, "free-consultation": 85, "request-demo": 85,
    "case-study": 70, "case-studies": 70, "results": 70,
    "services": 65, "solutions": 65, "about": 60,
    "blog": 30, "podcast": 25,
}
MIN_INTENT_SCORE = 50

def score_intent(pages):
    if not pages:
        return 30
    if isinstance(pages, str):
        pages = [pages]
    max_score = 20
    for page in pages:
        path = page.lower().strip("/")
        for pattern, score in PAGE_INTENT_SCORES.items():
            if pattern in path:
                max_score = max(max_score, score)
    return max_score

def determine_domain(email, website):
    if website:
        try:
            return urlparse(website if "://" in website else f"https://{website}").netloc.lower().replace("www.", "")
        except:
            pass
    if email and "@" in email:
        return email.split("@")[1].lower()
    return ""

def process_visitor(visitor):
    """Orchestrates Phase 2 Pipeline"""
    email = visitor.get("email") or visitor.get("business_email")
    if not email:
        return {"status": "skipped", "reason": "no email"}

    # Extraction robuste (Gère dict {"name": "val"} ou string "val")
    raw_company = visitor.get("company_name") or visitor.get("company") or "Unknown"
    company = raw_company.get("name") if isinstance(raw_company, dict) else str(raw_company)
    
    raw_name = visitor.get("name") or visitor.get("full_name") or visitor.get("person") or "Unknown"
    name = raw_name.get("name") if isinstance(raw_name, dict) else str(raw_name)

    title = visitor.get("job_title") or visitor.get("title") or "Unknown role"
    domain = determine_domain(email, visitor.get("company_website"))

    # 1. Intent Scoring (RB2B logic)
    pages = visitor.get("pages_visited") or visitor.get("page_views") or []
    intent_score = score_intent(pages)
    
    if intent_score < MIN_INTENT_SCORE:
        LOG.info(f"⏭️  Skipped {email}: Low intent ({intent_score} < {MIN_INTENT_SCORE})")
        return {"status": "skipped", "reason": f"low intent ({intent_score})"}

    # 2. Suppression Pipeline (HubSpot / Instantly logic)
    suppressed, reason = run_suppression_pipeline(email, company, domain)
    if suppressed:
        LOG.info(f"🚫 Suppressed {email}: {reason}")
        return {"status": "suppressed", "reason": reason}

    # 3. Validation -> Format as Lead for our DB
    lead = {
        "name": name,
        "email": email,
        "company_size": visitor.get("company_size", "medium"), # fallback
        "source": "rb2b_webhook",
        "need": "saas", 
    }
    
    # Enrichir & Scorer avec LeadScoringPro (notre système précédent)
    leads = asyncio.run(enrich_all([lead]))
    leads = score_all(leads)
    scored_lead = leads[0]
    
    # On ajoute le score d'intention au score du modèle pour avoir un score composite
    scored_lead["score"] = min(100, scored_lead["score"] + (intent_score / 2))
    
    # On met à jour la priorité car le score vient de monter grâce à l'intention
    from scorer import get_priority
    scored_lead["priority"] = get_priority(scored_lead["score"])
    
    # 4. Expert Panel AI Message Generation
    from messenger import add_messages
    leads = add_messages([scored_lead])
    scored_lead = leads[0]
    
    # 5. We save to DB
    save_leads([scored_lead])
    
    LOG.info(f"✅ Enrolled {email} from {company} (Int:{intent_score}, Total Score:{scored_lead['score']})")
    LOG.info(f"   💬 Expert Message Winner: {scored_lead['expert_variant']} ({scored_lead['expert_score']}/100)")
    
    return {"status": "enrolled", "email": email, "lead": scored_lead}

class RB2BWebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        import hmac, hashlib, os
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length)
        
        # Security: HMAC Verification
        webhook_secret = os.environ.get("WEBHOOK_SECRET", "")
        if webhook_secret:
            sig = self.headers.get("X-RB2B-Signature", "")
            expected = hmac.new(webhook_secret.encode(), body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                LOG.warning("⚠️  Unauthorized webhook attempt (Invalid Signature)")
                self.send_response(401)
                self.end_headers()
                return

        try:
            payload = json.loads(body)
        except Exception:
            self.send_response(400)
            self.end_headers()
            return

        visitors = payload if isinstance(payload, list) else [payload]
        results = [process_visitor(v) for v in visitors]

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        response_data = {
            "processed": len(results),
            "enrolled": sum(1 for r in results if r["status"] == "enrolled"),
            "suppressed": sum(1 for r in results if r["status"] == "suppressed"),
            "skipped": sum(1 for r in results if r["status"] == "skipped"),
        }
        self.wfile.write(json.dumps(response_data).encode())

    def log_message(self, format, *args):
        pass # Handle logs manually
