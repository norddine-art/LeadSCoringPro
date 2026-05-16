"""stripe_billing.py — Paiement avec Stripe + mode simulation v3"""
import os, sqlite3, json, secrets
from datetime import datetime
from database import DB_PATH

try:
    import stripe
    stripe.api_key = os.environ.get("STRIPE_SECRET_KEY", "")
    STRIPE_OK = bool(stripe.api_key and stripe.api_key.startswith("sk_"))
except ImportError:
    STRIPE_OK = False

PLANS = {
    "free":   {"name": "Free",   "price_id": None,    "credits": 10,   "price_usd": 0,  "leads_per_run": 10},
    "pro":    {"name": "Pro",    "price_id": os.environ.get("STRIPE_PRICE_PRO", ""),    "credits": 500,  "price_usd": 29, "leads_per_run": 100},
    "agency": {"name": "Agency", "price_id": os.environ.get("STRIPE_PRICE_AGENCY", ""),"credits": 9999, "price_usd": 99, "leads_per_run": 999},
}

def create_checkout_session(user_email: str, plan: str, success_url: str, cancel_url: str) -> dict:
    plan_info = PLANS.get(plan)
    if not plan_info or plan_info["price_usd"] == 0:
        return {"error": "Plan invalide"}

    # Mode Stripe réel
    if STRIPE_OK and plan_info["price_id"]:
        try:
            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                mode="subscription",
                customer_email=user_email,
                line_items=[{"price": plan_info["price_id"], "quantity": 1}],
                success_url=success_url + "?upgraded=" + plan,
                cancel_url=cancel_url,
                metadata={"plan": plan, "email": user_email}
            )
            return {"url": session.url, "session_id": session.id, "mode": "stripe"}
        except Exception as e:
            # Fallback simulation si Stripe craque mais on log
            print(f"DEBUG: Stripe Error: {e}")

    # Mode simulation (POC obligatoir pour LeadScoringPro v3 si pas de clé)
    sim_token = secrets.token_urlsafe(16)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT OR REPLACE INTO pending_upgrades (token, email, plan, created_at)
        VALUES (?,?,?,?)
    """, (sim_token, user_email, plan, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    
    # Correction URL simulation (v3)
    return {
        "url": f"/billing/simulate?token={sim_token}",
        "mode": "simulation",
        "message": "Demo mode — Stripe simulation"
    }

def confirm_simulated_payment(token: str) -> dict:
    """Confirme un paiement simulé (mode démo)."""
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT email, plan FROM pending_upgrades WHERE token=?", (token,)
    ).fetchone()
    if not row:
        conn.close()
        return {"success": False, "error": "Token invalide ou utilisé"}
    
    email, plan = row
    credits = PLANS[plan]["credits"]
    
    conn.execute("UPDATE users SET plan=?, credits=? WHERE email=?", (plan, credits, email))
    conn.execute("DELETE FROM pending_upgrades WHERE token=?", (token,))
    conn.commit()
    conn.close()
    return {"success": True, "plan": plan, "email": email}

def handle_webhook(payload: bytes, sig_header: str) -> dict:
    if not STRIPE_OK:
        return {"status": "skipped"}
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except Exception as e:
        return {"error": str(e)}
        
    if event["type"] == "checkout.session.completed":
        s = event["data"]["object"]
        email = s["metadata"].get("email")
        plan  = s["metadata"].get("plan")
        cid   = s.get("customer")
        if email and plan:
            conn = sqlite3.connect(DB_PATH)
            conn.execute("UPDATE users SET plan=?, credits=?, stripe_customer_id=? WHERE email=?",
                         (plan, PLANS[plan]["credits"], cid, email))
            conn.commit()
            conn.close()
            return {"status": "upgraded", "plan": plan}
            
    elif event["type"] == "customer.subscription.deleted":
        cid = event["data"]["object"]["customer"]
        conn = sqlite3.connect(DB_PATH)
        conn.execute("UPDATE users SET plan='free', credits=10 WHERE stripe_customer_id=?", (cid,))
        conn.commit()
        conn.close()
        return {"status": "downgraded"}
        
    return {"status": "ignored"}

def get_plan_limits(plan: str) -> dict:
    return PLANS.get(plan, PLANS["free"])
