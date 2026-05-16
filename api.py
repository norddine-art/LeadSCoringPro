import os
import sqlite3
import json
import smtplib
import logging
import re
import asyncio
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime

from fastapi import FastAPI, HTTPException, Header, Request, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, field_validator
from dotenv import load_dotenv
import uvicorn

# Config logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("app.log")]
)
LOG = logging.getLogger(__name__)

load_dotenv()

# App imports
from database import DB_PATH, init_db, save_leads, get_stats, get_all_leads
from auth import init_auth_db, create_user, login, verify_token, get_user_stats, consume_credit
from stripe_billing import create_checkout_session, handle_webhook, confirm_simulated_payment, PLANS, get_plan_limits
from security import setup_security, sanitize_input, validate_email, validate_password
from scraper import get_all_leads as get_hn_leads
from scraper_extended import get_all_extended_leads
from enricher import enrich_all
from scorer import score_all
from llm_messenger import add_llm_messages
from client_profile import save_client_profile, get_client_profile, REGIONS, TARGET_TYPES, get_scrapers_for_region
from ai_analyzer import batch_analyze_leads, generate_personalized_email
from scraper_regional import scrape_by_region

# Apollo-Grade v3 Services
from services.enrichment_service import WaterfallEnrichmentService
from services.scoring_engine import ApolloGradeScoringEngine
from services.sequences_service import SequencesEngine
from services.email_service import EmailService
from ai_analyzer import analyze_lead_intent, generate_personalized_email

load_dotenv()
init_db()
init_auth_db()

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="LeadScoringPro API", version="3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
setup_security(app)




@app.exception_handler(404)
async def not_found(request, exc):
    return JSONResponse(status_code=404, content={"error": "Resource not found", "path": str(request.url)})

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={"error": "Validation error", "details": str(exc)})

# Models
class RegisterModel(BaseModel):
    email: str
    password: str

class LoginModel(BaseModel):
    email: str
    password: str

class UpgradeModel(BaseModel):
    plan: str
    success_url: str
    cancel_url: str

class ProfileModel(BaseModel):
    first_name: str = ""
    last_name: str = ""
    company: str = ""
    sector: str = ""
    job_title: str = ""
    phone: str = ""
    website: str = ""
    linkedin: str = ""
    description: str = ""
    services: str = ""
    target_market: str = ""
    value_proposition: str = ""
    avatar_color: str = ""
    
    @field_validator('phone')
    def validate_phone(cls, v):
        if v and not re.match(r'^\+?[\d\s\-\(\)]{7,20}$', v):
            raise ValueError('Invalid phone format')
        return v

# Helper auth
def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant")
    token = authorization.replace("Bearer ", "")
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Token invalide ou expiré")
    return user

# ── Routes Auth ──────────────────────────────────────────────────────────────

@app.post("/api/auth/register")
def register(data: RegisterModel):
    if not validate_email(data.email):
        raise HTTPException(400, "Invalid email format")
    ok, msg = validate_password(data.password)
    if not ok:
        raise HTTPException(400, msg)
    data.email = sanitize_input(data.email, 254)
    result = create_user(data.email, data.password)
    if not result["success"]:
        raise HTTPException(400, detail=result["error"])
    return result

@app.post("/api/auth/login")
def login_route(data: LoginModel):
    result = login(data.email, data.password)
    if not result["success"]:
        raise HTTPException(status_code=401, detail=result["error"])
    return result

@app.post("/api/auth/logout")
def logout_route(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    token = authorization.replace("Bearer ", "")
    from auth import logout
    logout(token)
    return {"success": True}

@app.get("/api/auth/me")
def me(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide ou expiré")
    
    conn = sqlite3.connect("leads.db")
    row = conn.execute("""
        SELECT email, plan, credits,
               COALESCE(profile_json, '{}'),
               COALESCE(settings_json, '{}'),
               created_at
        FROM users WHERE id=?
    """, (user["id"],)).fetchone()
    
    leads_count = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE user_id=?", (user["id"],)
    ).fetchone()[0]
    
    conn.close()
    
    if not row:
        raise HTTPException(404, "User not found")
    
    result = {
        "id":     user["id"],
        "email":  row[0],
        "plan":   row[1] or "free",
        "credits": int(row[2] or 0),
        "leads_count": int(leads_count or 0),
        "created_at": row[5] or "",
    }
    
    # Ajouter les données profil si disponibles
    try:
        profile = json.loads(row[3]) if row[3] and row[3] != '{}' else {}
        result.update(profile)
    except:
        pass
    
    return result

# ── Routes Billing ───────────────────────────────────────────────────────────

@app.get("/api/billing/plans")
def get_plans():
    return {k: {**v, "price_id": None} for k,v in PLANS.items()}

@app.post("/api/billing/upgrade")
def upgrade(data: UpgradeModel, user: dict = Depends(get_current_user)):
    result = create_checkout_session(
        user_email=user["email"],
        plan=data.plan,
        success_url=data.success_url,
        cancel_url=data.cancel_url
    )
    return result

@app.get("/billing/simulate") # Keep outside /api as it's a direct HTML response for simulation
def billing_simulate(token: str):
    conn = sqlite3.connect("leads.db")
    row = conn.execute("SELECT email, plan FROM pending_upgrades WHERE token=?", (token,)).fetchone()
    conn.close()
    if not row: return HTMLResponse("Token invalide ou expiré", status_code=404)
    email, plan = row
    html = f"""
    <!DOCTYPE html><html><head><meta charset="UTF-8">
    <title>Payment — LeadScoringPro</title>
    <style>
    *{{margin:0;padding:0;box-sizing:border-box}}
    body{{background:#0f172a;color:#e2e8f0;font-family:'Segoe UI',sans-serif;
         display:flex;align-items:center;justify-content:center;min-height:100vh}}
    .card{{background:#1e293b;border:1px solid #334155;border-radius:16px;padding:40px;max-width:420px;width:100%;text-align:center}}
    h2{{color:#38bdf8;margin-bottom:8px}}
    .plan-badge{{background:#38bdf8;color:#0f172a;padding:4px 16px;border-radius:20px;
                 font-weight:700;display:inline-block;margin:12px 0}}
    .price{{font-size:48px;font-weight:700;margin:16px 0}}
    .price span{{font-size:18px;color:#64748b}}
    .note{{color:#64748b;font-size:13px;margin-bottom:24px}}
    button{{background:#38bdf8;color:#0f172a;border:none;padding:14px 32px;
            border-radius:10px;font-size:16px;font-weight:700;cursor:pointer;width:100%}}
    button:hover{{background:#7dd3fc}}
    .demo-note{{color:#f59e0b;font-size:12px;margin-top:16px}}
    </style></head><body>
    <div class="card">
      <h2>Complete Your Upgrade</h2>
      <div class="plan-badge">{plan.upper()}</div>
      <div class="price">${"29" if plan=="pro" else "99"}<span>/month</span></div>
      <p class="note">Account: {email}</p>
      <button onclick="confirmPay()">Confirm Payment</button>
      <p class="demo-note">Demo mode — no real charge will occur</p>
    </div>
    <script>
    async function confirmPay() {{
      const r = await fetch('/billing/simulate/confirm', {{
        method: 'POST',
        headers: {{'Content-Type':'application/json'}},
        body: JSON.stringify({{token: '{token}'}})
      }});
      const d = await r.json();
      if (d.success) {{
        alert('Upgrade successful! Welcome to ' + d.plan.toUpperCase());
        window.location.href = '/?upgraded=' + d.plan;
      }} else {{
        alert('Error: ' + d.error);
      }}
    }}
    </script></body></html>
    """
    return HTMLResponse(html)

@app.post("/billing/simulate/confirm")
def billing_simulate_confirm(data: dict):
    return confirm_simulated_payment(data.get("token", ""))

@app.post("/api/billing/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    return handle_webhook(payload, sig)

# ── Analytics réelles ─────────────────────────────────────────────────────────
@app.get("/api/analytics/real")
def real_analytics(authorization: str = Header(None)):
    """Analytics 100% réelles depuis SQLite."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(status_code=401, detail="Token invalide")
    
    conn = sqlite3.connect("leads.db")
    uid = user["id"]

    # Leads par jour (30 derniers jours)
    try:
        daily = conn.execute("""
            SELECT DATE(created_at) as day, COUNT(*) as count
            FROM leads WHERE user_id=? AND created_at IS NOT NULL
            AND created_at >= DATE('now','-30 days')
            GROUP BY day ORDER BY day ASC
        """, (uid,)).fetchall()
    except:
        daily = []

    # Distribution par source
    try:
        sources = conn.execute("""
            SELECT COALESCE(source,'unknown') as source, COUNT(*) as count
            FROM leads WHERE user_id=?
            GROUP BY source ORDER BY count DESC
        """, (uid,)).fetchall()
    except:
        sources = []

    # Distribution par industrie
    try:
        industries = conn.execute("""
            SELECT COALESCE(industry,'unknown') as industry, COUNT(*) as count
            FROM leads WHERE user_id=?
            GROUP BY industry ORDER BY count DESC
        """, (uid,)).fetchall()
    except:
        industries = []

    # Distribution par priorité
    try:
        priorities = conn.execute("""
            SELECT COALESCE(priority,'low') as priority, COUNT(*) as count
            FROM leads WHERE user_id=? GROUP BY priority
        """, (uid,)).fetchall()
    except:
        priorities = []

    # Outreach funnel
    try:
        outreach = conn.execute("""
            SELECT COALESCE(outreach_status,'pending') as status, COUNT(*) as count
            FROM leads WHERE user_id=? GROUP BY outreach_status
        """, (uid,)).fetchall()
    except:
        outreach = []

    # Totaux avec valeurs par défaut sécurisées
    try:
        totals_row = conn.execute("""
            SELECT
                COUNT(*) as total,
                ROUND(AVG(COALESCE(score, 0)), 1) as avg_score,
                SUM(CASE WHEN priority='high' THEN 1 ELSE 0 END) as high_count,
                SUM(CASE WHEN outreach_status='replied' THEN 1 ELSE 0 END) as replies
            FROM leads WHERE user_id=?
        """, (uid,)).fetchone()
        
        total_leads  = int(totals_row[0] or 0)
        avg_score    = float(totals_row[1] or 0)
        high_priority = int(totals_row[2] or 0)
        replies      = int(totals_row[3] or 0)
        # Calcul sécurisé du reply rate (jamais division par 0)
        reply_rate = round((replies / total_leads * 100), 1) if total_leads > 0 else 0.0
    except Exception as e:
        total_leads = high_priority = replies = 0
        avg_score = 0.0
        reply_rate = 0.0

    conn.close()

    return {
        "daily_leads":    [{"day": r[0], "count": int(r[1])} for r in daily],
        "by_source":      [{"source": r[0], "count": int(r[1])} for r in sources],
        "by_industry":    [{"industry": r[0], "count": int(r[1])} for r in industries],
        "by_priority":    [{"priority": r[0], "count": int(r[1])} for r in priorities],
        "outreach_funnel":[{"status": r[0], "count": int(r[1])} for r in outreach],
        "totals": {
            "total_leads":   total_leads,
            "avg_score":     avg_score,
            "high_priority": high_priority,
            "reply_rate":    reply_rate   # TOUJOURS un float, jamais undefined
        }
    }

# ── Leads API ────────────────────────────────────────────────────────────────
@app.get("/api/leads")
def get_leads_api(
    page: int = 1,
    size: int = 50,
    search: str = "",
    priority: str = None,
    source: str = None,
    authorization: str = Header(None)
):
    """Retourne les leads de l'utilisateur avec toutes les métriques Apollo-Grade v3."""
    user = get_current_user(authorization)
    offset = (page - 1) * size
    
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    
    # Base query - Select all columns for Apollo v3
    q = "SELECT *, COALESCE(outreach_status, 'pending') as status FROM leads WHERE user_id = ?"
    params = [user["id"]]
    
    if search:
        q += " AND (name LIKE ? OR relevance_reason LIKE ? OR industry LIKE ? OR company_name LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%", f"%{search}%"])
    
    if priority:
        q += " AND priority = ?"
        params.append(priority.lower())
    if source:
        q += " AND source = ?"
        params.append(source)
    
    # Count total
    count_q = f"SELECT COUNT(*) FROM ({q})"
    total = conn.execute(count_q, params).fetchone()[0]
    
    # Final results with pagination
    # Use final_score or score as fallback
    q += " ORDER BY COALESCE(final_score, score) DESC LIMIT ? OFFSET ?"
    params.extend([size, offset])
    
    rows = conn.execute(q, params).fetchall()
    conn.close()
    
    return {
        "leads": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "size": size
    }
    

# ── Endpoint : Preview et approbation des emails ─────────────────────────────

@app.get("/api/leads/{lead_id}/email-preview")
def get_email_preview(lead_id: int, user: dict = Depends(get_current_user)):
    """Retourne l'email généré pour un lead, prêt à être édité."""
    conn = sqlite3.connect("leads.db")
    row = conn.execute("""
        SELECT name, email_subject, email_body, email_approved, email_edited,
               contact_email, contact_linkedin, contact_twitter, relevance_reason,
               personalized_hook, score, priority
        FROM leads WHERE id=? AND user_id=?
    """, (lead_id, user["id"])).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Lead introuvable")
    return {
        "lead_id": lead_id,
        "lead_name": row[0],
        "email_subject": row[1] or "",
        "email_body": row[2] or "",
        "approved": bool(row[3]),
        "edited": bool(row[4]),
        "contact": {"email": row[5], "linkedin": row[6], "twitter": row[7]},
        "context": {"reason": row[8], "hook": row[9], "score": row[10], "priority": row[11]}
    }

@app.patch("/api/leads/{lead_id}/email-preview")
def update_email_preview(lead_id: int, data: dict, user: dict = Depends(get_current_user)):
    """Le client modifie le contenu de l'email avant envoi."""
    subject = data.get("email_subject", "")
    body = data.get("email_body", "")
    conn = sqlite3.connect("leads.db")
    conn.execute("""
        UPDATE leads SET email_subject=?, email_body=?, email_edited=1
        WHERE id=? AND user_id=?
    """, (subject[:300], body[:3000], lead_id, user["id"]))
    conn.commit(); conn.close()
    return {"success": True, "message": "Email modifié avec succès"}

@app.post("/api/leads/{lead_id}/email-approve")
def approve_email(lead_id: int, user: dict = Depends(get_current_user)):
    """Le client approuve l'email — il sera mis en file d'envoi."""
    conn = sqlite3.connect("leads.db")
    conn.execute("UPDATE leads SET email_approved=1 WHERE id=? AND user_id=?",
                 (lead_id, user["id"]))
    conn.commit(); conn.close()
    return {"success": True, "queued": True}

@app.post("/api/leads/{lead_id}/email-regenerate")
async def regenerate_email(lead_id: int, user: dict = Depends(get_current_user)):
    """Regénère l'email avec l'IA (nouvelle version)."""
    client_profile = get_client_profile(user["id"])
    conn = sqlite3.connect("leads.db")
    row = conn.execute("""
        SELECT name, relevance_reason, personalized_hook, industry, buying_intent, language
        FROM leads WHERE id=? AND user_id=?
    """, (lead_id, user["id"])).fetchone()
    conn.close()
    if not row: raise HTTPException(404, "Lead introuvable")
    
    lead_data = {
        "name": row[0], "relevance_reason": row[1], "personalized_hook": row[2],
        "industry": row[3], "buying_intent": row[4], "language": row[5] or "fr"
    }
    new_email = await generate_personalized_email(lead_data, client_profile)
    conn = sqlite3.connect("leads.db")
    conn.execute("UPDATE leads SET email_subject=?, email_body=?, email_edited=0 WHERE id=? AND user_id=?",
                 (new_email.get("subject",""), new_email.get("body",""), lead_id, user["id"]))
    conn.commit(); conn.close()
    return {"success": True, "email": new_email}

# ── Endpoint : Batch approve + send ──────────────────────────────────────────

@app.post("/api/leads/batch-send")
async def batch_send_approved(user: dict = Depends(get_current_user)):
    """Envoie tous les emails approuvés par le client."""
    conn = sqlite3.connect("leads.db")
    approved = conn.execute("""
        SELECT id, name, contact_email, email_subject, email_body
        FROM leads WHERE user_id=? AND email_approved=1 AND outreach_status='pending'
        AND contact_email IS NOT NULL AND contact_email != ''
    """, (user["id"],)).fetchall()
    conn.close()
    
    if not approved:
        raise HTTPException(400, "Aucun email approuvé avec adresse email valide en attente d'envoi")
    
    sent = 0
    errors = []
    
    # Récupérer config SMTP
    conn = sqlite3.connect("leads.db")
    smtp_row = conn.execute("SELECT smtp_json FROM users WHERE id=?", (user["id"],)).fetchone()
    conn.close()
    
    if not smtp_row or not smtp_row[0] or smtp_row[0] == '{}':
        raise HTTPException(400, "SMTP non configuré. Impossible d'envoyer les emails.")
    
    smtp_config = json.loads(smtp_row[0])
    
    for lead_id, name, email, subject, body in approved:
        try:
            # Envoi réel via SMTP
            msg = MIMEMultipart()
            msg["From"] = f"{smtp_config.get('from_name', 'LeadScoringPro')} <{smtp_config['smtp_user']}>"
            msg["To"] = email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain"))
            
            with smtplib.SMTP(smtp_config['smtp_host'], int(smtp_config['smtp_port']), timeout=10) as s:
                s.ehlo()
                s.starttls()
                s.login(smtp_config['smtp_user'], smtp_config['smtp_password'])
                s.send_message(msg)
                
            conn = sqlite3.connect("leads.db")
            conn.execute("UPDATE leads SET outreach_status='sent' WHERE id=?", (lead_id,))
            conn.commit(); conn.close()
            sent += 1
        except Exception as e:
            errors.append(f"{name} ({email}): {str(e)}")
            
    return {"sent": sent, "errors": errors, "total_approved": len(approved)}

@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: int, user: dict = Depends(get_current_user)):
    conn = sqlite3.connect("leads.db")
    result = conn.execute(
        "DELETE FROM leads WHERE id=? AND user_id=?", (lead_id, user["id"])
    )
    deleted = conn.execute("SELECT changes()").fetchone()[0]
    conn.commit()
    conn.close()
    if deleted == 0:
        raise HTTPException(404, "Lead not found or not authorized")
    return {"success": True, "deleted_id": lead_id}

@app.get("/api/stats")
def get_dashboard_stats(user: dict = Depends(get_current_user)):
    """Résumé complet pour le tableau de bord v3."""
    conn = sqlite3.connect("leads.db")
    conn.row_factory = sqlite3.Row
    
    total = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (user["id"],)).fetchone()[0]
    high = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND priority='high'", (user["id"],)).fetchone()[0]
    sent = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND outreach_status='sent'", (user["id"],)).fetchone()[0]
    approved = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND email_approved=1", (user["id"],)).fetchone()[0]
    
    # Coût IA
    ai_stats = conn.execute("SELECT total_ai_cost_usd FROM users WHERE id=?", (user["id"],)).fetchone()
    ai_cost = ai_stats[0] if ai_stats else 0
    
    conn.close()
    return {
        "total_leads": total,
        "high_priority": high,
        "emails_sent": sent,
        "emails_approved": approved,
        "ai_cost_usd": round(ai_cost, 4),
        "credits": user["credits"],
        "plan": user["plan"]
    }

@app.get("/api/analytics/campaigns")
def get_campaign_analytics(user: dict = Depends(get_current_user)):
    """Statistiques d'A/B testing pour les campagnes d'email."""
    try:
        from feedback_engine import get_campaign_stats
        return get_campaign_stats(user["id"])
    except Exception as e:
        LOG.error(f"Campaign analytics error: {e}")
        return [{"variant_name": "A", "total_opens": 0, "total_replies": 0, "total_sent": 0, "open_rate": 0.0, "reply_rate": 0.0}]

@app.get("/api/analytics/ai-costs")
def get_ai_cost_details(user: dict = Depends(get_current_user)):
    """Détail des coûts d'API Claude par opération."""
    conn = sqlite3.connect("leads.db")
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT operation, model, SUM(cost_usd) as total_cost, COUNT(*) as count
        FROM ai_usage_logs
        WHERE user_id = ?
        GROUP BY operation, model
    """, (user["id"],)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ── Webhooks de Tracking Apollo-Grade ─────────────────────────────────────────
from services.tracking_service import BehavioralTrackingService
from services.feedback_loop import FeedbackLoopService
from fastapi import Response
from fastapi.responses import RedirectResponse

tracking_service = BehavioralTrackingService()
feedback_loop = FeedbackLoopService()

@app.get("/track/open/{token}")
async def track_open(token: str):
    """Pixel de tracking - enregistre l'ouverture d'un email."""
    data = tracking_service.decode_token(token)
    if data and data.get("type") == "open":
        lead_id = data.get("lead_id")
        email_id = data.get("email_id")
        
        conn = sqlite3.connect(DB_PATH)
        conn.execute("""
            INSERT INTO behavioral_events (lead_id, email_id, event_type)
            VALUES (?, ?, 'email_open')
        """, (lead_id, email_id))
        
        # Un open est un signal positif léger
        # Si c'est le 3ème open, on booste un peu le score
        open_count = conn.execute(
            "SELECT COUNT(*) FROM behavioral_events WHERE lead_id=? AND event_type='email_open'", 
            (lead_id,)
        ).fetchone()[0]
        
        if open_count >= 3:
            conn.execute("UPDATE leads SET final_score = MIN(100, final_score + 5) WHERE id=?", (lead_id,))
            
        conn.commit()
        conn.close()
        LOG.info(f"Email open tracked for lead {lead_id}")

    return Response(
        content=tracking_service.TRANSPARENT_PIXEL,
        media_type="image/gif"
    )

@app.get("/track/click/{token}")
async def track_click(token: str):
    """Tracking de clic - enregistre et redirige."""
    data = tracking_service.decode_token(token)
    if data and data.get("type") == "click":
        lead_id = data.get("lead_id")
        target_url = data.get("url")
        
        conn = sqlite3.connect(DB_PATH)
        conn.execute("""
            INSERT INTO behavioral_events (lead_id, event_type, url)
            VALUES (?, 'link_click', ?)
        """, (lead_id, target_url))
        
        # Un clic est un signal positif fort -> +10 points
        conn.execute("UPDATE leads SET final_score = MIN(100, final_score + 10) WHERE id=?", (lead_id,))
        conn.commit()
        conn.close()
        
        LOG.info(f"Link click tracked for lead {lead_id} -> {target_url}")
        return RedirectResponse(url=target_url)
    
    return RedirectResponse(url="/")


@app.get("/api/leads/export/csv")
def export_leads_csv(user: dict = Depends(get_current_user)):
    """Exportation des leads en CSV (Pro/Agency)."""
    if user["plan"] == "free":
        raise HTTPException(403, "L'export CSV est réservé aux plans Pro et Agency.")
        
    from reporter import export_csv
    conn = sqlite3.connect("leads.db")
    conn.row_factory = sqlite3.Row
    leads = conn.execute("SELECT * FROM leads WHERE user_id=?", (user["id"],)).fetchall()
    conn.close()
    
    leads_list = [dict(l) for l in leads]
    filename = f"leads_export_{user['id']}.csv"
    path = export_csv(leads_list, path=filename)
    
    return FileResponse(path=path, filename="LeadScoringPro_Export.csv", media_type="text/csv")

@app.get("/api/leads/stream")
async def stream_leads(authorization: str = Header(None)):
    user = get_current_user(authorization)
    
    async def event_generator():
        last_count = 0
        while True:
            try:
                conn = sqlite3.connect("leads.db")
                count = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (user["id"],)).fetchone()[0]
                conn.close()
                if count != last_count:
                    last_count = count
                    yield f"data: {json.dumps({'leads_count': count})}\n\n"
                await asyncio.sleep(15)
            except Exception as e:
                LOG.error(f"SSE Error: {e}")
                await asyncio.sleep(30)
    
    return StreamingResponse(event_generator(), media_type="text/event-stream")

# ── Autopilot v3 Pipeline ───────────────────────────────────────────────────

def save_leads_user_v3(leads: list, user_id: int) -> tuple:
    """Sauvegarde les leads Apollo-Grade v3 avec Data Graph et Scoring Layers."""
    conn = sqlite3.connect(DB_PATH)
    saved = skipped = 0
    now = datetime.now().isoformat()
    for l in leads:
        try:
            # Sérialisation JSON des colonnes tech_stack, hiring_signals, contributing_factors
            tech_stack = json.dumps(l.get("tech_stack")) if l.get("tech_stack") else None
            hiring_signals = json.dumps(l.get("hiring_signals")) if l.get("hiring_signals") else None
            contributing_factors = json.dumps(l.get("contributing_factors")) if l.get("contributing_factors") else None
            detected_signals = json.dumps(l.get("detected_signals") or [])

            conn.execute("""
                INSERT INTO leads
                (user_id, name, source, industry, final_score, score, priority,
                 contact_email, contact_name, job_title, seniority_level,
                 company_name, company_size, annual_revenue_estimate, funding_stage,
                 tech_stack, hiring_signals, enrichment_source, enrichment_confidence,
                 enriched_at, intent_score, intent_level, business_score,
                 urgency_score, budget_score, rating, score_explanation,
                 contributing_factors, recommended_style, detected_signals,
                 email_subject, email_body, ai_analyzed, relevance_reason,
                 created_at, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(name, source) DO UPDATE SET
                    final_score=excluded.final_score,
                    score=excluded.score,
                    priority=excluded.priority,
                    job_title=excluded.job_title,
                    seniority_level=excluded.seniority_level,
                    enriched_at=excluded.enriched_at,
                    rating=excluded.rating,
                    score_explanation=excluded.score_explanation,
                    email_subject=excluded.email_subject,
                    email_body=excluded.email_body,
                    ai_analyzed=excluded.ai_analyzed,
                    relevance_reason=excluded.relevance_reason,
                    updated_at=excluded.updated_at
            """, (
                user_id, l.get("name"), l.get("source"), l.get("industry"),
                l.get("final_score", 0), l.get("final_score", 0), l.get("priority", "low"),
                l.get("contact_email"), l.get("contact_name"), l.get("job_title"), l.get("seniority_level"),
                l.get("company_name"), l.get("company_size"), l.get("annual_revenue_estimate"), l.get("funding_stage"),
                tech_stack, hiring_signals, l.get("enrichment_source"), l.get("enrichment_confidence", 0.0),
                l.get("enriched_at"), l.get("intent_score", 0), l.get("intent_level", "low"),
                l.get("business_score", 0), l.get("urgency_score", 0), l.get("budget_score", 0),
                l.get("rating"), l.get("score_explanation"), contributing_factors,
                l.get("recommended_style"), detected_signals,
                l.get("email_subject"), l.get("email_body"), 1 if l.get("ai_analyzed") else 0,
                l.get("relevance_reason"), now, now
            ))
            if conn.execute("SELECT changes()").fetchone()[0] > 0:
                saved += 1
            else:
                skipped += 1
        except Exception as e:
            LOG.error(f"Save lead v3 error: {e}")
            skipped += 1
    conn.commit()
    conn.close()
    return saved, skipped

@app.post("/api/autopilot/run")
async def run_autopilot_endpoint(user: dict = Depends(get_current_user)):
    """Lance le pipeline Autopilot v3 (Scrape -> Enrich -> Score -> Sequence)."""
    if user["credits"] <= 0:
        raise HTTPException(402, "No credits left. Please upgrade your plan.")

    # 0. Initialisation des services v3
    enricher = WaterfallEnrichmentService()
    scorer = ApolloGradeScoringEngine()
    sequences = SequencesEngine()

    # settings (default for now)
    sources = ["hn_hiring", "reddit", "producthunt"]

    # 1. Scraper
    LOG.info(f"Starting Autopilot v3 for user {user['id']}...")
    hn_leads = get_hn_leads(limit=5) # Limité pour le test
    ext_leads = get_all_extended_leads(sources=sources)
    all_leads = hn_leads + ext_leads

    if not all_leads:
        return {"status": "success", "message": "No new leads found."}

    # 2. Pipeline Apollo-Grade v3
    final_processed_leads = []
    for raw_lead in all_leads:
        try:
            # Formatage initial
            lead_data = {
                "name": raw_lead.get("name"),
                "source": raw_lead.get("source"),
                "raw_content": raw_lead.get("raw_content", raw_lead.get("message", "")),
                "contact_website": raw_lead.get("contact_website"),
                "user_id": user["id"]
            }

            # A. Enrichment Waterfall
            enriched = await enricher.enrich(lead_data)

            # B. Scoring Hybride (Apollo Structure)
            apollo_res = scorer.calculate(enriched, ml_score=50.0)
            enriched.update(apollo_res)
            
            final_processed_leads.append(enriched)
        except Exception as e:
            LOG.error(f"Error processing lead: {e}")
            continue

    # Save leads
    saved, skipped = save_leads_user_v3(final_processed_leads, user["id"])

    # Consume credit
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE users SET credits=credits-1 WHERE id=?", (user["id"],))
    new_credits = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()[0]
    conn.commit()
    conn.close()

    return {
        "status": "success",
        "leads_found": len(all_leads),
        "processed": len(final_processed_leads),
        "saved": saved,
        "credits_remaining": new_credits
    }


# ── Scraping Endpoints (Ajoutés pour le frontend) ─────────────────────────────

@app.post("/api/scrape")
async def scrape_leads_endpoint(user: dict = Depends(get_current_user)):
    """Endpoint de scraping standard - lance le scraping basé sur le profil client."""
    if user["credits"] <= 0:
        raise HTTPException(402, "No credits left. Please upgrade your plan.")

    client_profile = get_client_profile(user["id"])
    if not client_profile.get("sector"):
        raise HTTPException(400, "Profil de vente incomplet. Configurez votre secteur et région d'abord.")

    plan_limit = {"free": 10, "pro": 50, "agency": 200}.get(user["plan"], 10)

    # Scraping régional
    try:
        raw_leads = await scrape_by_region(client_profile)
    except Exception as e:
        LOG.error(f"Scraping error: {e}")
        raw_leads = []

    if not raw_leads:
        return {"status": "success", "leads_found": 0, "message": "Aucun lead trouvé récemment."}

    # Analyse IA
    try:
        qualified_leads = await batch_analyze_leads(raw_leads[:plan_limit], user["id"])
    except Exception as e:
        LOG.error(f"AI Analysis error: {e}")
        qualified_leads = raw_leads[:plan_limit]

    # Sauvegarde
    saved, skipped = save_leads_user_v2(qualified_leads, user["id"])

    # Débit crédit
    conn = sqlite3.connect("leads.db")
    conn.execute("UPDATE users SET credits = MAX(0, credits - 1) WHERE id=?", (user["id"],))
    conn.commit()
    new_credits = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()[0]
    conn.close()

    return {
        "status": "success",
        "total_collected": len(raw_leads),
        "ai_qualified": len(qualified_leads),
        "saved": saved,
        "skipped": skipped,
        "credits_remaining": int(new_credits)
    }


@app.post("/api/scrape/regional")
async def scrape_regional_endpoint(user: dict = Depends(get_current_user)):
    """Endpoint de scraping régional - scrape par région configurée."""
    if user["credits"] <= 0:
        raise HTTPException(402, "No credits left. Please upgrade your plan.")

    client_profile = get_client_profile(user["id"])
    if not client_profile.get("region"):
        raise HTTPException(400, "Région non configurée. Utilisez l'onboarding d'abord.")

    plan_limit = {"free": 10, "pro": 50, "agency": 200}.get(user["plan"], 10)

    # Scraping
    try:
        raw_leads = await scrape_by_region(client_profile)
    except Exception as e:
        LOG.error(f"Regional scraping error: {e}")
        raw_leads = []

    if not raw_leads:
        return {"status": "success", "leads_found": 0, "message": "Aucun lead trouvé.", "scrapers_used": []}

    # Stats par source
    source_counts = {}
    for lead in raw_leads:
        src = lead.get("source", "unknown")
        source_counts[src] = source_counts.get(src, 0) + 1

    # Limiter pour économiser les crédits IA
    limited_leads = raw_leads[:plan_limit]

    return {
        "status": "success",
        "leads_found": len(raw_leads),
        "leads": limited_leads,
        "source_breakdown": source_counts,
        "message": f"{len(raw_leads)} leads collectés. Traitez-les avec l'IA pour le scoring."
    }

# Note: Pour le pipeline complet Apollo v3, utilisez /api/autopilot/run
# Le code suivant continue l'endpoint autopilot/run...


# ── Analytics API ────────────────────────────────────────────────────────────

@app.get("/api/analytics/real")
def get_analytics_real(user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    
    # Totals
    totals = conn.execute("""
        SELECT 
            COUNT(*) as total_leads,
            ROUND(AVG(score), 1) as avg_score,
            ROUND(CAST(SUM(CASE WHEN outreach_status='replied' THEN 1 ELSE 0 END) AS REAL) / MAX(COUNT(*), 1) * 100, 1) as reply_rate
        FROM leads WHERE user_id=?
    """, (user["id"],)).fetchone()
    
    # By industry (Top 5)
    by_industry = conn.execute("""
        SELECT industry, COUNT(*) as count FROM leads 
        WHERE user_id=? AND industry IS NOT NULL AND industry != ''
        GROUP BY industry ORDER BY count DESC LIMIT 5
    """, (user["id"],)).fetchall()
    
    # By Priority
    by_priority = conn.execute("""
        SELECT priority, COUNT(*) as count FROM leads 
        WHERE user_id=? GROUP BY priority
    """, (user["id"],)).fetchall()
    
    # Daily (Last 7 days)
    daily = conn.execute("""
        SELECT strftime('%Y-%m-%d', created_at) as day, COUNT(*) as count 
        FROM leads WHERE user_id=? 
        GROUP BY day ORDER BY day DESC LIMIT 7
    """, (user["id"],)).fetchall()
    
    # By Source
    by_source = conn.execute("""
        SELECT source, COUNT(*) as count FROM leads 
        WHERE user_id=? GROUP BY source ORDER BY count DESC LIMIT 5
    """, (user["id"],)).fetchall()
    
    conn.close()
    
    return {
        "totals": {
            "total_leads": totals["total_leads"] or 0,
            "avg_score": totals["avg_score"] or 0,
            "reply_rate": totals["reply_rate"] or 0
        },
        "by_industry": [dict(r) for r in by_industry],
        "by_priority": [dict(r) for r in by_priority],
        "daily_leads": [dict(r) for r in reversed(daily)],
        "by_source": [dict(r) for r in by_source]
    }

@app.get("/api/analytics/pipeline-velocity")
async def pipeline_velocity(user = Depends(get_current_user), days: int = 30):
    """Vélocité du pipeline : nouveaux leads/jour sur les N derniers jours."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    data = conn.execute("""
        SELECT 
            DATE(created_at) as date,
            COUNT(*) as leads_added,
            AVG(score) as avg_score,
            COUNT(CASE WHEN priority = 'high' THEN 1 END) as high_priority
        FROM leads
        WHERE user_id = ? 
          AND created_at >= DATE('now', ?)
        GROUP BY date
        ORDER BY date ASC
    """, [user["id"], f"-{days} days"]).fetchall()
    conn.close()
    return {"velocity": [dict(r) for r in data]}

@app.get("/api/analytics/lead-quality")
async def lead_quality(user = Depends(get_current_user)):
    """Répartition Apollo-style : Excellent / Good / Fair / Not a fit."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    data = conn.execute("""
        SELECT 
            COALESCE(rating, 'Not a fit') as rating,
            COUNT(*) as count,
            AVG(final_score) as avg_score
        FROM leads
        WHERE user_id = ?
        GROUP BY rating
    """, [user["id"]]).fetchall()
    conn.close()
    return {"quality_distribution": [dict(r) for r in data]}

@app.get("/api/analytics/industry-insight")
async def industry_insight(user = Depends(get_current_user)):
    """Top industries avec le meilleur taux de conversion (reply_received)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    data = conn.execute("""
        SELECT 
            l.industry,
            COUNT(*) as total_leads,
            AVG(l.final_score) as avg_score,
            COUNT(CASE WHEN be.event_type = 'reply_received' THEN 1 END) as replies,
            ROUND(
                COUNT(CASE WHEN be.event_type = 'reply_received' THEN 1 END) * 100.0 / MAX(COUNT(*), 1), 1
            ) as reply_rate
        FROM leads l
        LEFT JOIN behavioral_events be ON l.id = be.lead_id
        WHERE l.user_id = ? AND l.industry IS NOT NULL AND l.industry != ''
        GROUP BY l.industry
        ORDER BY reply_rate DESC
        LIMIT 10
    """, [user["id"]]).fetchall()
    conn.close()
    return {"industry_insights": [dict(r) for r in data]}

@app.get("/api/analytics/conversion-funnel")
async def conversion_funnel(user = Depends(get_current_user)):
    """Funnel complet Apollo-style."""
    conn = sqlite3.connect(DB_PATH)
    uid = user["id"]
    
    discovered = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (uid,)).fetchone()[0]
    enriched = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND enriched_at IS NOT NULL", (uid,)).fetchone()[0]
    scored_high = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND final_score >= 75", (uid,)).fetchone()[0]
    contacted = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND outreach_status='sent'", (uid,)).fetchone()[0]
    opened = conn.execute("SELECT COUNT(DISTINCT lead_id) FROM behavioral_events be JOIN leads l ON be.lead_id = l.id WHERE l.user_id=? AND be.event_type='email_open'", (uid,)).fetchone()[0]
    replied = conn.execute("SELECT COUNT(DISTINCT lead_id) FROM behavioral_events be JOIN leads l ON be.lead_id = l.id WHERE l.user_id=? AND be.event_type='reply_received'", (uid,)).fetchone()[0]
    
    conn.close()
    return {
        "funnel": {
            "discovered": discovered,
            "enriched": enriched,
            "scored_high": scored_high,
            "contacted": contacted,
            "opened": opened,
            "replied": replied
        }
    }

# ── Autopilot v2 Pipeline ───────────────────────────────────────────────────

def save_leads_user_v2(leads: list, user_id: int) -> tuple:
    """Sauvegarde les leads enrichis v2 avec colonnes Intelligence Engine."""
    conn = sqlite3.connect("leads.db")
    saved = skipped = 0
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for l in leads:
        try:
            name = str(l.get("name") or "")[:200]
            source = str(l.get("source") or "")
            # Sérialiser les champs JSON
            detected_signals_json = json.dumps(l.get("detected_signals") or [])
            layer_json = json.dumps({
                k: l[k] for k in ["layer1_understanding", "layer2_intent", "layer3_business",
                                   "layer4_scoring", "layer5_messages"]
                if k in l
            }) if any(k in l for k in ["layer1_understanding"]) else None

            conn.execute("""
                INSERT INTO leads
                (user_id, name, source, industry, score, priority,
                 raw_content, contact_email, contact_linkedin, contact_twitter,
                 contact_whatsapp, contact_website, location, lead_type,
                 estimated_budget, buying_intent, relevance_reason, personalized_hook,
                 ai_analyzed, email_subject, email_body, outreach_status, created_at,
                 intent_score, intent_level, business_score, fit_score, confidence,
                 detected_signals, messages_direct, messages_storytelling,
                 messages_solution, recommended_style, layer_json, score_explanation)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(name, source) DO UPDATE SET
                    score=excluded.score,
                    priority=excluded.priority,
                    relevance_reason=excluded.relevance_reason,
                    personalized_hook=excluded.personalized_hook,
                    ai_analyzed=excluded.ai_analyzed,
                    email_subject=excluded.email_subject,
                    email_body=excluded.email_body,
                    industry=excluded.industry,
                    location=excluded.location,
                    intent_score=excluded.intent_score,
                    intent_level=excluded.intent_level,
                    business_score=excluded.business_score,
                    fit_score=excluded.fit_score,
                    confidence=excluded.confidence,
                    detected_signals=excluded.detected_signals,
                    messages_direct=excluded.messages_direct,
                    messages_storytelling=excluded.messages_storytelling,
                    messages_solution=excluded.messages_solution,
                    recommended_style=excluded.recommended_style,
                    layer_json=excluded.layer_json,
                    score_explanation=excluded.score_explanation
            """, (
                user_id, name, source, str(l.get("industry") or ""),
                l.get("score", 0), str(l.get("priority") or "low"),
                str(l.get("raw_content") or "")[:4000],
                l.get("contact_email"), l.get("contact_linkedin"),
                l.get("contact_twitter"), l.get("contact_whatsapp"), l.get("contact_website"),
                l.get("location"), str(l.get("lead_type") or "individual"),
                str(l.get("estimated_budget") or "low"), str(l.get("buying_intent") or "low"),
                str(l.get("relevance_reason") or "")[:500], str(l.get("personalized_hook") or "")[:500],
                1 if l.get("ai_analyzed") else 0,
                str(l.get("email_subject") or "")[:300], str(l.get("email_body") or "")[:3000],
                str(l.get("outreach_status") or "pending"),
                ts,
                l.get("intent_score", 0),
                str(l.get("intent_level") or "low"),
                l.get("business_score", 0),
                l.get("fit_score", 0),
                str(l.get("confidence") or "low"),
                detected_signals_json,
                str(l.get("messages_direct") or "")[:3000],
                str(l.get("messages_storytelling") or "")[:3000],
                str(l.get("messages_solution") or "")[:3000],
                str(l.get("recommended_style") or ""),
                layer_json,
                str(l.get("score_explanation") or "")[:300],
            ))
            saved += 1
        except Exception as e:
            import traceback
            LOG.error(f"DB v2 save error: {e}\n{traceback.format_exc()}")
            skipped += 1
    conn.commit(); conn.close()
    return saved, skipped

@app.post("/api/autopilot/v2/run")
async def run_autopilot_v2(user: dict = Depends(get_current_user)):
    """Nouveau pipeline autopilot avec agent IA et scraping régional."""
    if user["credits"] <= 0:
        raise HTTPException(402, "Crédits insuffisants. Passez au plan supérieur.")

    client_profile = get_client_profile(user["id"])
    if not client_profile.get("sector"):
        raise HTTPException(400, "Profil de vente incomplet. Configurez votre secteur et région d'abord.")

    plan_limit = {"free": 10, "pro": 50, "agency": 200}.get(user["plan"], 10)

    # 1. Scraping régional (rapide)
    try:
        raw_leads = await scrape_by_region(client_profile)
    except Exception as e:
        LOG.error(f"Scraping v2 error: {e}")
        raw_leads = []

    if not raw_leads:
        return {"status": "success", "leads_found": 0, "message": "Aucun lead trouvé récemment."}

    # 2. Analyse IA sémantique (limitée pour éviter timeout)
    # On ne fait l'analyse IA que sur les 5 premiers leads pour rester rapide
    max_ai_leads = min(5, plan_limit)
    try:
        qualified_leads = await batch_analyze_leads(raw_leads[:max_ai_leads], user["id"])
    except Exception as e:
        LOG.error(f"AI Analysis v2 error: {e}")
        qualified_leads = raw_leads[:max_ai_leads]

    # Pour les autres leads, on les garde sans analyse IA complète
    remaining_leads = raw_leads[max_ai_leads:plan_limit]
    all_leads = qualified_leads + remaining_leads

    # 3. Sauvegarde
    saved, skipped = save_leads_user_v2(all_leads, user["id"])

    # 4. Débit crédit (1 crédit par run réussi)
    conn = sqlite3.connect("leads.db")
    conn.execute("UPDATE users SET credits = MAX(0, credits - 1) WHERE id=?", (user["id"],))
    conn.commit()
    new_credits = conn.execute("SELECT credits FROM users WHERE id=?", (user["id"],)).fetchone()[0]
    conn.close()

    return {
        "status": "success",
        "total_collected": len(raw_leads),
        "ai_qualified": len(qualified_leads),
        "saved": saved,
        "skipped": skipped,
        "credits_remaining": int(new_credits),
        "next_step": "Veuillez réviser les leads et approuver les emails avant l'envoi."
    }

# ── Intelligence Engine Endpoint ─────────────────────────────────────────────

@app.get("/api/leads/{lead_id}/intelligence")
def get_lead_intelligence(lead_id: int, user: dict = Depends(get_current_user)):
    """Retourne les données 5-layer complètes d'un lead."""
    conn = sqlite3.connect("leads.db")
    row = conn.execute("""
        SELECT name, score, priority, intent_score, intent_level,
               business_score, fit_score, confidence, detected_signals,
               messages_direct, messages_storytelling, messages_solution,
               recommended_style, score_explanation, layer_json,
               relevance_reason, personalized_hook, buying_intent,
               estimated_budget, industry, source
        FROM leads WHERE id=? AND user_id=?
    """, (lead_id, user["id"])).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Lead introuvable")
    keys = ["name", "score", "priority", "intent_score", "intent_level",
            "business_score", "fit_score", "confidence", "detected_signals",
            "messages_direct", "messages_storytelling", "messages_solution",
            "recommended_style", "score_explanation", "layer_json",
            "relevance_reason", "personalized_hook", "buying_intent",
            "estimated_budget", "industry", "source"]
    data = dict(zip(keys, row))
    # Parse JSON fields
    try:
        data["detected_signals"] = json.loads(data["detected_signals"]) if data["detected_signals"] else []
    except: data["detected_signals"] = []
    try:
        data["layer_json"] = json.loads(data["layer_json"]) if data["layer_json"] else None
    except: data["layer_json"] = None
    return data

@app.post("/api/leads/{lead_id}/email-regenerate")
async def regenerate_email(lead_id: int, user: dict = Depends(get_current_user)):
    """Regénère l'email d'un lead via Grok IA."""
    conn = sqlite3.connect("leads.db")
    row = conn.execute("SELECT * FROM leads WHERE id=? AND user_id=?", (lead_id, user["id"])).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "Lead introuvable")
    
    # Construire le lead dict depuis la row
    cols = [desc[0] for desc in conn.execute("PRAGMA table_info(leads)").description] if False else None
    lead = {"id": lead_id, "name": row[2] if len(row) > 2 else "", "user_id": user["id"]}
    
    # Simple query for the lead data
    conn2 = sqlite3.connect("leads.db")
    conn2.row_factory = sqlite3.Row
    lead_row = conn2.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
    conn2.close()
    if lead_row:
        lead = dict(lead_row)
    
    try:
        from ai_analyzer import generate_personalized_email
        email_data = await generate_personalized_email(lead, user["id"])
        if email_data:
            # Sauvegarder
            conn3 = sqlite3.connect("leads.db")
            conn3.execute(
                "UPDATE leads SET email_subject=?, email_body=? WHERE id=? AND user_id=?",
                (email_data.get("email_subject", ""), email_data.get("email_body", ""), lead_id, user["id"])
            )
            conn3.commit()
            conn3.close()
            return {"status": "ok", "email": email_data}
    except Exception as e:
        LOG.error(f"Email regen failed: {e}")
    
    raise HTTPException(500, "Erreur de régénération")

# ── Client-Side Support Endpoints ───────────────────────────────────────────

@app.post("/api/autopilot/v2/fetch-raw")
async def fetch_raw_leads(user: dict = Depends(get_current_user)):
    """Récupère les leads bruts (scrapping) sans passer par l'IA."""
    client_profile = get_client_profile(user["id"])
    region = client_profile.get("region", "global")
    try:
        raw_leads = await scrape_by_region(client_profile)
        # Nettoyage minimal pour le transfert (réduire le poids JSON)
        for l in raw_leads:
            if "raw_content" in l:
                l["raw_content"] = l["raw_content"][:3000] # Limite pour Puter
        return {"status": "success", "leads": raw_leads, "client_profile": client_profile}
    except Exception as e:
        LOG.error(f"Fetch raw error: {e}")
        raise HTTPException(500, detail=str(e))

@app.post("/api/leads/save-analyzed")
async def save_analyzed_leads_endpoint(data: dict, user: dict = Depends(get_current_user)):
    """Sauvegarde les leads analysés par le client (Puter.js)."""
    leads = data.get("leads", [])
    if not leads:
        return {"success": True, "saved": 0}
    
    saved, skipped = save_leads_user_v2(leads, user["id"])
    
    # Débit crédit
    conn = sqlite3.connect("leads.db")
    conn.execute("UPDATE users SET credits=MAX(0, credits-1) WHERE id=?", (user["id"],))
    conn.commit(); conn.close()
    
    return {"success": True, "saved": saved, "skipped": skipped}

# ── Profile API ──────────────────────────────────────────────────────────────

@app.get("/api/profile")
def get_profile(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    conn = sqlite3.connect("leads.db")
    row = conn.execute(
        "SELECT email, plan, credits, COALESCE(profile_json, '{}') FROM users WHERE id=?",
        (user["id"],)
    ).fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(404, "User not found")
    
    base = {"email": row[0], "plan": row[1], "credits": row[2]}
    try:
        profile_data = json.loads(row[3]) if row[3] else {}
        base.update(profile_data)
    except:
        pass
    return base


@app.post("/api/profile")
def save_profile(profile: ProfileModel, authorization: str = Header(None)):
    user = get_current_user(authorization)
    
    # profile est déjà validé par Pydantic ici
    # Mais par sécurité on applique la consigne :
    allowed = ["first_name", "last_name", "company", "sector", "job_title", "phone", "website", "linkedin", "description", "services", "target_market", "value_proposition", "avatar_color"]
    clean = {k: str(v)[:500] for k, v in profile.model_dump().items() if k in allowed and v}
    try:
        json_str = json.dumps(clean, ensure_ascii=True)  # Valide la sérialisation
    except (ValueError, TypeError) as e:
        raise HTTPException(400, f"Données invalides: {e}")
        
    conn = sqlite3.connect("leads.db")
    conn.execute(
        "UPDATE users SET profile_json=? WHERE id=?",
        (json_str, user["id"])
    )
    conn.commit()
    conn.close()
    return {"success": True, "saved": list(clean.keys())}


# ── Email Setup API ──────────────────────────────────────────────────────────

@app.get("/api/email/config")
def get_email_config(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    conn = sqlite3.connect("leads.db")
    row = conn.execute(
        "SELECT COALESCE(smtp_json, '{}') FROM users WHERE id=?",
        (user["id"],)
    ).fetchone()
    conn.close()
    
    if not row or not row[0] or row[0] == '{}':
        return {"configured": False}
    
    try:
        config = json.loads(row[0])
        # Ne jamais retourner le vrai mot de passe
        safe = {k: v for k, v in config.items() if k != "smtp_password"}
        safe["password_set"] = bool(config.get("smtp_password"))
        safe["configured"] = True
        return safe
    except:
        return {"configured": False}


@app.post("/api/email/config")
def save_email_config(config: dict, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    required = ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "from_name"]
    missing = [f for f in required if not config.get(f)]
    if missing:
        raise HTTPException(400, f"Champs manquants: {', '.join(missing)}")
    
    # Si le mot de passe est '***', garder l'ancien
    if config.get("smtp_password") == "***":
        conn = sqlite3.connect("leads.db")
        old_row = conn.execute(
            "SELECT smtp_json FROM users WHERE id=?", (user["id"],)
        ).fetchone()
        conn.close()
        if old_row and old_row[0]:
            old_config = json.loads(old_row[0])
            config["smtp_password"] = old_config.get("smtp_password", "")
    
    conn = sqlite3.connect("leads.db")
    conn.execute(
        "UPDATE users SET smtp_json=? WHERE id=?",
        (json.dumps(config), user["id"])
    )
    conn.commit()
    conn.close()
    return {"success": True, "host": config["smtp_host"], "user": config["smtp_user"]}


@app.post("/api/email/test")
def test_email_config(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    conn = sqlite3.connect("leads.db")
    row = conn.execute(
        "SELECT smtp_json, email FROM users WHERE id=?", (user["id"],)
    ).fetchone()
    conn.close()
    
    if not row or not row[0] or row[0] == '{}':
        raise HTTPException(400, "Email non configuré. Configure d'abord ton SMTP.")
    
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    
    c = json.loads(row[0])
    dest_email = row[1]
    
    try:
        msg = MIMEMultipart()
        msg["From"] = f"{c.get('from_name','LeadScoringPro')} <{c['smtp_user']}>"
        msg["To"]   = dest_email
        msg["Subject"] = "✅ LeadScoringPro — Test Email Successful"
        body = f"""Hello!

Your email is correctly configured for LeadScoringPro.

Configuration:
- SMTP Host: {c['smtp_host']}:{c['smtp_port']}
- From: {c.get('from_name')} <{c['smtp_user']}>

You're all set to send outreach emails!

— LeadScoringPro Team"""
        msg.attach(MIMEText(body, "plain"))
        
        with smtplib.SMTP(c["smtp_host"], int(c["smtp_port"]), timeout=10) as s:
            s.ehlo()
            s.starttls()
            s.login(c["smtp_user"], c["smtp_password"])
            s.send_message(msg)
        
        return {"success": True, "message": f"Test email sent to {dest_email}"}
    except smtplib.SMTPAuthenticationError:
        raise HTTPException(400, "Authentication failed. Check your email/app password.")
    except smtplib.SMTPConnectError:
        raise HTTPException(400, f"Cannot connect to {c['smtp_host']}:{c['smtp_port']}")
    except Exception as e:
        raise HTTPException(400, f"SMTP Error: {str(e)}")


# ── SMTP Settings Endpoint (Alias pour compatibilité frontend) ────────────────

@app.post("/api/settings/smtp")
def save_smtp_settings(config: dict, authorization: str = Header(None)):
    """Sauvegarde la configuration SMTP de l'utilisateur."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")

    required = ["smtp_host", "smtp_port", "smtp_user", "smtp_password", "from_name"]
    missing = [f for f in required if not config.get(f)]
    if missing:
        raise HTTPException(400, f"Champs manquants: {', '.join(missing)}")

    # Si le mot de passe est '***', garder l'ancien
    if config.get("smtp_password") == "***":
        conn = sqlite3.connect("leads.db")
        old_row = conn.execute(
            "SELECT smtp_json FROM users WHERE id=?", (user["id"],)
        ).fetchone()
        conn.close()
        if old_row and old_row[0]:
            old_config = json.loads(old_row[0])
            config["smtp_password"] = old_config.get("smtp_password", "")

    conn = sqlite3.connect("leads.db")
    conn.execute(
        "UPDATE users SET smtp_json=? WHERE id=?",
        (json.dumps(config), user["id"])
    )
    conn.commit()
    conn.close()
    return {"success": True, "host": config["smtp_host"], "user": config["smtp_user"]}


# ── Settings API ─────────────────────────────────────────────────────────────

@app.get("/api/settings")
def get_settings(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    conn = sqlite3.connect("leads.db")
    row = conn.execute(
        "SELECT COALESCE(settings_json, '{}') FROM users WHERE id=?",
        (user["id"],)
    ).fetchone()
    conn.close()
    
    try:
        return json.loads(row[0]) if row[0] else {}
    except:
        return {}


@app.post("/api/settings")
def save_settings(settings: dict, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token manquant")
    from auth import verify_token
    user = verify_token(authorization.replace("Bearer ", ""))
    if not user:
        raise HTTPException(401, "Token invalide")
    
    conn = sqlite3.connect("leads.db")
    conn.execute(
        "UPDATE users SET settings_json=? WHERE id=?",
        (json.dumps(settings), user["id"])
    )
    conn.commit()
    conn.close()
    return {"success": True}


# ── Endpoints Onboarding ─────────────────────────────────────────────────────

@app.get("/api/onboarding/options")
def get_onboarding_options():
    """Retourne les régions et types de cibles disponibles."""
    return {
        "regions": {k: {"label": v["label"], "languages": v["languages"]} for k,v in REGIONS.items()},
        "target_types": TARGET_TYPES,
        "sectors_examples": [
            "Vente de comptes Spotify Premium", "Services de design graphique",
            "Développement d'applications mobiles", "Coaching en ligne",
            "Vente de formations digitales", "Agence SEO/SEA",
            "Logiciels SaaS B2B", "E-commerce mode et lifestyle",
            "Consulting en cybersécurité"
        ]
    }



@app.get("/api/onboarding/profile")
def get_onboarding_profile(user: dict = Depends(get_current_user)):
    return get_client_profile(user["id"])

@app.post("/api/onboarding/profile")
def save_onboarding_profile(profile: dict, user: dict = Depends(get_current_user)):
    missing = [f for f in ["sector", "region"] if not profile.get(f)]
    if missing: raise HTTPException(400, f"Champs requis: {', '.join(missing)}")
    if profile.get("region") not in REGIONS:
        raise HTTPException(400, f"Région invalide. Options: {list(REGIONS.keys())}")
    save_client_profile(user["id"], profile)
    scrapers = get_scrapers_for_region(profile["region"])
    return {"success": True, "scrapers_available": len(scrapers),
            "scrapers_list": scrapers, "ready_to_scan": True}


# ── Outreach FUNNEL (Phase 4) ──────────────────────────────────────────────────

@app.get("/api/leads/{lead_id}/email")
async def preview_lead_email(lead_id: int, user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    lead = conn.execute("SELECT * FROM leads WHERE id=? AND user_id=?", (lead_id, user["id"])).fetchone()
    conn.close()
    
    if not lead:
        raise HTTPException(status_code=404, detail="Lead non trouvé")
    
    lead_dict = dict(lead)
    
    # Si déjà généré, on retourne
    if lead_dict.get("email_body"):
        return {
            "subject": lead_dict.get("email_subject"),
            "body": lead_dict.get("email_body"),
            "approved": bool(lead_dict.get("email_approved")),
            "edited": bool(lead_dict.get("email_edited"))
        }
    
    # Sinon, on génère via IA
    from ai_analyzer import generate_personalized_email
    email_data = await generate_personalized_email(lead_dict, user["id"])
    
    if not email_data:
        return {"error": "Échec de la génération IA. Veuillez réessayer."}
        
    # Sauvegarde temporaire du brouillon
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        UPDATE leads SET email_subject=?, email_body=?, email_approved=0 
        WHERE id=?
    """, (email_data["email_subject"], email_data["email_body"], lead_id))
    conn.commit()
    conn.close()
    
    return {
        "subject": email_data["email_subject"],
        "body": email_data["email_body"],
        "approved": 0,
        "edited": 0
    }

@app.patch("/api/leads/{lead_id}/email")
async def update_lead_email(lead_id: int, data: dict, user: dict = Depends(get_current_user)):
    subject = data.get("subject")
    body = data.get("body")
    
    if not subject or not body:
        raise HTTPException(status_code=400, detail="Sujet et corps requis")
        
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("""
        UPDATE leads SET email_subject=?, email_body=?, email_edited=1
        WHERE id=? AND user_id=?
    """, (subject, body, lead_id, user["id"]))
    conn.commit()
    updated = cur.rowcount
    conn.close()
    
    if updated == 0:
        raise HTTPException(status_code=404, detail="Lead non trouvé")
    return {"success": True}

@app.post("/api/leads/{lead_id}/approve")
async def approve_lead_email(lead_id: int, user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute("""
        UPDATE leads SET email_approved=1 
        WHERE id=? AND user_id=?
    """, (lead_id, user["id"]))
    conn.commit()
    updated = cur.rowcount
    conn.close()
    
    if updated == 0:
        raise HTTPException(status_code=404, detail="Lead non trouvé")
    return {"success": True}

@app.post("/api/email/send/{lead_id}")
async def send_email_api(lead_id: int, user: dict = Depends(get_current_user)):
    """Envoi RÉEL d'un email via SMTP configuré."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    lead = conn.execute("SELECT * FROM leads WHERE id=? AND user_id=?", (lead_id, user["id"])).fetchone()
    conn.close()
    
    if not lead:
        raise HTTPException(status_code=404, detail="Lead non trouvé")
    
    if not lead["contact_email"]:
        raise HTTPException(status_code=400, detail="Le lead n'a pas d'adresse email.")

    if not lead["email_body"]:
        # Tenter une génération à la volée si vide
        from ai_analyzer import generate_personalized_email
        email_data = await generate_personalized_email(dict(lead), user["id"])
        if email_data:
            subject = email_data["email_subject"]
            body = email_data["email_body"]
        else:
            raise HTTPException(status_code=400, detail="L'email est vide et n'a pas pu être généré.")
    else:
        subject = lead["email_subject"]
        body = lead["email_body"]

    # Envoi réel via EmailService
    email_service = EmailService()
    success = await email_service.send_email(
        user_id=user["id"],
        to_email=lead["contact_email"],
        subject=subject,
        body=body
    )
    
    if success:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE leads SET outreach_status='sent', email_approved=1 WHERE id=?", (lead_id,))
        conn.commit()
        conn.close()
        return {"success": True, "message": f"Email envoyé avec succès à {lead['name']}"}
    else:
        raise HTTPException(status_code=500, detail="Échec de l'envoi SMTP. Vérifiez votre configuration Gmail et votre mot de passe d'application.")



# Servir le Dashboard (SPA Catch-all)
@app.get("/{full_path:path}")
async def serve_dashboard(full_path: str):
    if full_path == "":
        full_path = "index.html"
    
    file_path = os.path.join("dashboard", full_path)
    if os.path.isfile(file_path):
        return FileResponse(file_path)
    
    # Fallback pour SPA (ex: /login, /register gérés par le JS)
    return FileResponse("dashboard/index.html")

# Final startup
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=5051)
