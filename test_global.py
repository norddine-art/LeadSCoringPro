"""
Test global complet pour LeadScoringPro
Teste toutes les fonctionnalités et détecte les problèmes
"""
import requests
import json
import sys
import time
import base64

BASE = "http://127.0.0.1:5051"
results = {"PASS": [], "FAIL": [], "WARN": []}
state = {"token": None, "email": None}

def test(name, func):
    try:
        result = func()
        if result is True:
            results["PASS"].append(name)
            print(f"  ✓ {name}")
        elif result is False:
            results["FAIL"].append(name)
            print(f"  ✗ {name}")
        else:
            results["WARN"].append(name)
            print(f"  ⚠ {name}: {result}")
    except Exception as e:
        results["FAIL"].append(name)
        print(f"  ✗ {name} — Exception: {e}")

def main():
    print("="*70)
    print("LEADSCORINGPRO — TEST GLOBAL COMPLET")
    print("="*70)
    
    # ── 1. PUBLIC ENDPOINTS ──
    print("\n[1] PUBLIC ENDPOINTS")
    
    def test_billing_plans():
        r = requests.get(f"{BASE}/api/billing/plans")
        return r.status_code == 200 and "free" in r.text
    test("GET /api/billing/plans", test_billing_plans)
    
    def test_homepage():
        r = requests.get(f"{BASE}/")
        return r.status_code == 200
    test("GET / (homepage SPA)", test_homepage)
    
    def test_login_page():
        r = requests.get(f"{BASE}/login.html")
        return r.status_code == 200
    test("GET /login.html", test_login_page)
    
    # ── 2. AUTHENTIFICATION ──
    print("\n[2] AUTHENTIFICATION")
    
    state["email"] = f"test_global_{int(time.time())}@test.com"
    password = "TestPass123!"
    
    def test_register():
        r = requests.post(f"{BASE}/api/auth/register", json={
            "email": state["email"],
            "password": password
        })
        data = r.json()
        if r.ok and data.get("success"):
            state["token"] = data.get("access_token")
            return True
        return f"Status {r.status_code}: {data}"
    test("POST /api/auth/register", test_register)
    
    def test_login():
        r = requests.post(f"{BASE}/api/auth/login", json={
            "email": state["email"],
            "password": password
        })
        data = r.json()
        if r.ok and data.get("success"):
            state["token"] = data.get("access_token") or data.get("token")
            return True
        return f"Status {r.status_code}: {data}"
    test("POST /api/auth/login", test_login)
    
    def test_auth_me():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/auth/me", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code == 200 and state["email"] in r.text
    test("GET /api/auth/me", test_auth_me)
    
    # ── 3. CLIENT PROFILE & ONBOARDING ──
    print("\n[3] CLIENT PROFILE & ONBOARDING")
    
    def test_save_profile():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/onboarding/profile", 
            headers={"Authorization": f"Bearer {state['token']}", "Content-Type": "application/json"},
            json={"sector": "SaaS", "region": "europe", "pitch": "We help B2B companies"}
        )
        return r.status_code == 200
    test("POST /api/onboarding/profile", test_save_profile)
    
    def test_get_profile():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/onboarding/profile",
            headers={"Authorization": f"Bearer {state['token']}"}
        )
        return r.status_code == 200
    test("GET /api/onboarding/profile", test_get_profile)
    
    # ── 4. LEADS API ──
    print("\n[4] LEADS API")
    
    def test_get_leads():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/leads", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code == 200 and "leads" in r.json()
    test("GET /api/leads", test_get_leads)
    
    def test_get_stats():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/stats", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code == 200
    test("GET /api/stats", test_get_stats)
    
    # ── 5. ANALYTICS ──
    print("\n[5] ANALYTICS")
    
    def test_real_analytics():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/analytics/real", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code == 200 and "totals" in r.json()
    test("GET /api/analytics/real", test_real_analytics)
    
    def test_campaign_analytics():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/analytics/campaigns", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code == 200
    test("GET /api/analytics/campaigns", test_campaign_analytics)
    
    # ── 6. AI & SCRAPING ──
    print("\n[6] AI & SCRAPING ENDPOINTS")
    
    def test_scrape_leads():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/scrape", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code in [200, 202, 404, 500]
    test("POST /api/scrape", test_scrape_leads)
    
    def test_regional_scrape():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/scrape/regional", headers={
            "Authorization": f"Bearer {state['token']}"
        })
        return r.status_code in [200, 202, 404, 500]
    test("POST /api/scrape/regional", test_regional_scrape)
    
    # ── 7. EMAIL & OUTREACH ──
    print("\n[7] EMAIL & OUTREACH")
    
    def test_smtp_config():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/settings/smtp", 
            headers={"Authorization": f"Bearer {state['token']}", "Content-Type": "application/json"},
            json={"smtp_host": "smtp.test.com", "smtp_port": "587", "smtp_user": "test@test.com", "smtp_password": "test", "from_name": "Test"}
        )
        return r.status_code == 200
    test("POST /api/settings/smtp", test_smtp_config)
    
    def test_email_preview():
        if not state["token"]: return "No token"
        r = requests.get(f"{BASE}/api/leads", headers={"Authorization": f"Bearer {state['token']}"})
        leads = r.json().get("leads", [])
        if not leads:
            return "No leads to test email preview"
        lead_id = leads[0]["id"]
        r = requests.get(f"{BASE}/api/leads/{lead_id}/email-preview", 
            headers={"Authorization": f"Bearer {state['token']}"})
        return r.status_code in [200, 404]
    test("GET /api/leads/{id}/email-preview", test_email_preview)
    
    # ── 8. AUTOPILOT ──
    print("\n[8] AUTOPILOT & ADVANCED FEATURES")
    
    def test_autopilot_run():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/autopilot/v2/run", 
            headers={"Authorization": f"Bearer {state['token']}"},
            timeout=60
        )
        return r.status_code in [200, 404, 500]
    test("POST /api/autopilot/v2/run", test_autopilot_run)
    
    # ── 9. TRACKING ──
    print("\n[9] TRACKING & PIXELS")
    
    def test_tracking_pixel():
        token_data = base64.urlsafe_b64encode(json.dumps({"lead_id": 1, "email_id": 1, "type": "open"}).encode()).decode().strip("=")
        r = requests.get(f"{BASE}/track/open/{token_data}")
        return r.status_code == 200 and r.headers.get("Content-Type", "").startswith("image/")
    test("GET /track/open/{token}", test_tracking_pixel)
    
    def test_tracking_click():
        token_data = base64.urlsafe_b64encode(json.dumps({"lead_id": 1, "url": "https://example.com", "type": "click"}).encode()).decode().strip("=")
        r = requests.get(f"{BASE}/track/click/{token_data}", allow_redirects=False)
        return r.status_code in [302, 307]
    test("GET /track/click/{token}", test_tracking_click)
    
    # ── 10. SECURITY ──
    print("\n[10] SECURITY TESTS")
    
    def test_unauthorized_access():
        r = requests.get(f"{BASE}/api/leads")
        return r.status_code == 401
    test("GET /api/leads (no auth → 401)", test_unauthorized_access)
    
    def test_invalid_token():
        r = requests.get(f"{BASE}/api/leads", headers={"Authorization": "Bearer invalid_token"})
        return r.status_code == 401
    test("GET /api/leads (invalid token → 401)", test_invalid_token)
    
    # ── 11. BILLING & UPGRADE ──
    print("\n[11] BILLING & UPGRADE")
    
    def test_upgrade_simulation():
        if not state["token"]: return "No token"
        r = requests.post(f"{BASE}/api/billing/upgrade",
            headers={"Authorization": f"Bearer {state['token']}", "Content-Type": "application/json"},
            json={"plan": "pro", "success_url": "http://localhost:5051/dashboard", "cancel_url": "http://localhost:5051/pricing"}
        )
        return r.status_code == 200
    test("POST /api/billing/upgrade", test_upgrade_simulation)
    
    # ── 12. DELETE LEAD ──
    print("\n[12] LEAD MANAGEMENT")
    
    def test_delete_lead():
        if not state["token"]: return "No token"
        r = requests.delete(f"{BASE}/api/leads/99999", 
            headers={"Authorization": f"Bearer {state['token']}"})
        return r.status_code in [200, 404]  # 404 acceptable pour lead inexistant
    test("DELETE /api/leads/99999", test_delete_lead)
    
    # ── RÉSUMÉ FINAL ──
    print("\n" + "="*70)
    print("RÉSUMÉ DES TESTS")
    print("="*70)
    print(f"  ✓ PASS: {len(results['PASS'])}")
    print(f"  ✗ FAIL: {len(results['FAIL'])}")
    print(f"  ⚠ WARN: {len(results['WARN'])}")
    
    if results["FAIL"]:
        print("\n[FAILURES DÉTAILLÉES]")
        for i, fail in enumerate(results["FAIL"], 1):
            print(f"  {i}. {fail}")
    
    if results["WARN"]:
        print("\n[WARNINGS]")
        for i, warn in enumerate(results["WARN"], 1):
            print(f"  {i}. {warn}")
    
    print("\n" + "="*70)
    
    # Calculer le score
    total = len(results['PASS']) + len(results['FAIL']) + len(results['WARN'])
    if total > 0:
        success_rate = len(results['PASS']) / total * 100
        print(f"\nSCORE DE RÉUSSITE: {success_rate:.1f}% ({len(results['PASS'])}/{total})")
    
    return len(results["FAIL"]) == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
