"""
=== AUDIT COMPLET LeadScoringPro ===
Tests séquentiels: Modules 1-6
"""
import requests, json, time, sys

BASE = "http://127.0.0.1:5051"
RESULTS = {}
TOKEN = None
TEST_EMAIL = f"audit_{int(time.time())}@test.com"
TEST_PASS = "AuditPass123!"

def section(name):
    print(f"\n{'='*60}")
    print(f"  {name}")
    print(f"{'='*60}")

def test(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    icon = "+" if condition else "!"
    print(f"  [{icon}] {name}: {status}" + (f" -- {detail}" if detail else ""))
    RESULTS[name] = condition
    return condition

# ============================================================
#  MODULE 1 — INFRASTRUCTURE
# ============================================================
section("MODULE 1 — INFRASTRUCTURE & DEMARRAGE")

# Test 1.1: Server is reachable
try:
    r = requests.get(f"{BASE}/", timeout=5)
    test("1.1 Server reachable", r.status_code in [200, 404], f"status={r.status_code}")
except Exception as e:
    test("1.1 Server reachable", False, str(e))

# Test 1.2: API docs accessible
try:
    r = requests.get(f"{BASE}/docs", timeout=5)
    test("1.2 API docs (/docs)", r.status_code == 200)
except Exception as e:
    test("1.2 API docs (/docs)", False, str(e))

# Test 1.3: Static files served
try:
    r = requests.get(f"{BASE}/login.html", timeout=5)
    test("1.3 Static files (login.html)", r.status_code == 200 and "LeadScoring" in r.text)
except Exception as e:
    test("1.3 Static files (login.html)", False, str(e))

# ============================================================
#  MODULE 2 — AUTHENTIFICATION
# ============================================================
section("MODULE 2 — AUTHENTIFICATION (JWT)")

# Test 2.1: Register
try:
    r = requests.post(f"{BASE}/api/auth/register", json={"email": TEST_EMAIL, "password": TEST_PASS}, timeout=10)
    data = r.json()
    ok = r.status_code == 200 and data.get("success") == True
    test("2.1 Register new user", ok, f"status={r.status_code}, body={json.dumps(data)[:120]}")
except Exception as e:
    test("2.1 Register new user", False, str(e))

# Test 2.2: Register duplicate
try:
    r = requests.post(f"{BASE}/api/auth/register", json={"email": TEST_EMAIL, "password": TEST_PASS}, timeout=10)
    test("2.2 Duplicate register blocked", r.status_code >= 400, f"status={r.status_code}")
except Exception as e:
    test("2.2 Duplicate register blocked", False, str(e))

# Test 2.3: Login
try:
    r = requests.post(f"{BASE}/api/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASS}, timeout=10)
    data = r.json()
    TOKEN = data.get("access_token") or data.get("token")
    ok = r.status_code == 200 and TOKEN is not None
    test("2.3 Login returns JWT", ok, f"token={'yes' if TOKEN else 'MISSING'}")
except Exception as e:
    test("2.3 Login returns JWT", False, str(e))

# Test 2.4: Login wrong password
try:
    r = requests.post(f"{BASE}/api/auth/login", json={"email": TEST_EMAIL, "password": "wrongpassword"}, timeout=10)
    test("2.4 Wrong password -> 401", r.status_code == 401)
except Exception as e:
    test("2.4 Wrong password -> 401", False, str(e))

# Test 2.5: Protected route with valid token
try:
    r = requests.get(f"{BASE}/api/auth/me", headers={"Authorization": f"Bearer {TOKEN}"}, timeout=10)
    data = r.json()
    test("2.5 /auth/me with valid token", r.status_code == 200 and "email" in data, f"data={json.dumps(data)[:100]}")
except Exception as e:
    test("2.5 /auth/me with valid token", False, str(e))

# Test 2.6: Protected route without token
try:
    r = requests.get(f"{BASE}/api/auth/me", timeout=10)
    test("2.6 /auth/me without token -> 401", r.status_code == 401)
except Exception as e:
    test("2.6 /auth/me without token -> 401", False, str(e))

# Test 2.7: Protected route with bad token
try:
    r = requests.get(f"{BASE}/api/auth/me", headers={"Authorization": "Bearer invalidtoken123"}, timeout=10)
    test("2.7 /auth/me with bad token -> 401", r.status_code == 401)
except Exception as e:
    test("2.7 /auth/me with bad token -> 401", False, str(e))

# Test 2.8: Get leads (protected)
try:
    r = requests.get(f"{BASE}/api/leads", headers={"Authorization": f"Bearer {TOKEN}"}, timeout=10)
    test("2.8 GET /api/leads (protected)", r.status_code == 200, f"status={r.status_code}")
except Exception as e:
    test("2.8 GET /api/leads (protected)", False, str(e))

# Test 2.9: Get leads without token
try:
    r = requests.get(f"{BASE}/api/leads", timeout=10)
    test("2.9 GET /api/leads no token -> 401", r.status_code == 401)
except Exception as e:
    test("2.9 GET /api/leads no token -> 401", False, str(e))

# ============================================================
#  MODULE 3 — SCORING ENGINE
# ============================================================
section("MODULE 3 — SCORING ENGINE (5 Layers)")

sys.path.insert(0, ".")
from intelligence_engine import process_lead

# Test 3A: Strong signals lead
print("\n  --- Test 3A: Lead with strong signals ---")
r3a = process_lead(
    raw_text="We are a SaaS startup urgently looking for a marketing automation tool. Budget of $50k approved. Need solution ASAP, our team of 25 is ready to onboard. Just raised Series A.",
    source="producthunt",
    source_date="2026-04-10",
    user_pitch="AI-powered lead scoring and outreach automation for B2B",
    ml_score=70.0,
    lead_name="HighIntentCorp"
)
test("3A.1 Score > 75 (strong lead)", r3a["score"] > 75, f"score={r3a['score']}")
test("3A.2 Intent level = high", r3a["intent_level"] == "high", f"intent_level={r3a['intent_level']}")
test("3A.3 3 messages generated", all([r3a.get("messages_direct"), r3a.get("messages_storytelling"), r3a.get("messages_solution")]), f"direct={'yes' if r3a.get('messages_direct') else 'NO'}")
test("3A.4 Score 0-100 clamped", 0 <= r3a["score"] <= 100)
test("3A.5 Confidence = high", r3a["confidence"] == "high", f"confidence={r3a['confidence']}")
test("3A.6 Priority = high", r3a["priority"].lower() == "high", f"priority={r3a['priority']}")
test("3A.7 score_explanation not empty", len(r3a.get("score_explanation", "")) > 10, f"explanation={r3a.get('score_explanation','')[:60]}")

# Check scoring formula: intent*0.40 + business*0.30 + ml*0.20 + source*0.10
breakdown = r3a.get("layer4_scoring", {}).get("score_breakdown", {})
test("3A.8 Breakdown has 4 components", len(breakdown) == 4, f"components={list(breakdown.keys())}")

# Check message length (< 150 words each)
for style in ["messages_direct", "messages_storytelling", "messages_solution"]:
    msg = r3a.get(style, "") or ""
    wcount = len(msg.split())
    test(f"3A.9 {style} < 150 words", wcount < 150, f"words={wcount}")

# recommended_style logic: HIGH -> direct
test("3A.10 HIGH intent -> recommended=direct", r3a.get("recommended_style") == "direct", f"recommended={r3a.get('recommended_style')}")

# Test 3B: Ambiguous / medium lead
print("\n  --- Test 3B: Ambiguous lead ---")
r3b = process_lead(
    raw_text="We are exploring different options for our e-commerce platform. Might consider upgrading next quarter.",
    source="reddit_entrepreneur",
    source_date="2026-04-08",
    user_pitch="E-commerce automation platform",
    ml_score=40.0,
    lead_name="MaybeBuyer Inc"
)
test("3B.1 Score between 25-75", 25 <= r3b["score"] <= 75, f"score={r3b['score']}")
test("3B.2 Intent = low or medium", r3b["intent_level"] in ["low", "medium"], f"intent={r3b['intent_level']}")

# Test 3C: Empty / garbage text
print("\n  --- Test 3C: Empty / garbage lead ---")
r3c = process_lead(
    raw_text="",
    source="hackernews",
    source_date="2026-04-10",
    user_pitch="B2B SaaS",
    ml_score=10.0,
    lead_name=""
)
test("3C.1 Empty text no crash", True, "No exception raised")
test("3C.2 Empty text score < 30", r3c["score"] < 30, f"score={r3c['score']}")
test("3C.3 Score >= 0", r3c["score"] >= 0, f"score={r3c['score']}")

# Test 3C2: special chars
r3c2 = process_lead(
    raw_text='<script>alert("xss")</script> \x00\x01\x02 émojis 🚀🎯 "quotes" & ampersands',
    source="twitter",
    source_date="2026-04-10",
    user_pitch="test",
    ml_score=10.0,
    lead_name="XSS_Test<>"
)
test("3C.4 Special chars no crash", True, f"score={r3c2['score']}")

# Test 3D: High intent but anti-bias (score > 80 needs 2+ signals)
print("\n  --- Test 3D: Anti-bias rule ---")
r3d_signals = r3a["layer2_intent"]["detected_signals"]
positive_signals = [s for s in r3d_signals if s["weight"] > 0]
test("3D.1 Score>80 has 2+ positive signals", len(positive_signals) >= 2 if r3a["score"] > 80 else True, f"positive_signals={len(positive_signals)}")

# Test 3E: Layer structure completeness
print("\n  --- Test 3E: JSON structure ---")
test("3E.1 layer1_understanding exists", "layer1_understanding" in r3a)
test("3E.2 layer2_intent exists", "layer2_intent" in r3a)
test("3E.3 layer3_business exists", "layer3_business" in r3a)
test("3E.4 layer4_scoring exists", "layer4_scoring" in r3a)
test("3E.5 layer5_messages exists", "layer5_messages" in r3a)
l1 = r3a["layer1_understanding"]
test("3E.6 L1 has industry", "industry" in l1, f"industry={l1.get('industry')}")
test("3E.7 L1 has company_size", "company_size" in l1)
test("3E.8 L1 has need", "need" in l1)

# Test LOW score leads should NOT have messages
print("\n  --- Test 3F: Low-score message suppression ---")
r3f = process_lead(
    raw_text="Just a random blog post about cooking recipes and weekend hobbies.",
    source="hackernews",
    source_date="2026-04-01",
    user_pitch="B2B SaaS lead scoring",
    ml_score=5.0,
    lead_name="CookingBlog"
)
test("3F.1 Low score < 45", r3f["score"] < 45, f"score={r3f['score']}")
has_msgs = any([r3f.get("messages_direct"), r3f.get("messages_storytelling"), r3f.get("messages_solution")])
test("3F.2 Low score -> no messages", not has_msgs, f"has_msgs={has_msgs}")

# ============================================================
#  MODULE 4 — AUTOPILOT / API ENDPOINTS
# ============================================================
section("MODULE 4 — AUTOPILOT & LEAD ENDPOINTS")

AUTH = {"Authorization": f"Bearer {TOKEN}"}

# Test 4.1: Analytics endpoint
try:
    r = requests.get(f"{BASE}/api/analytics/real", headers=AUTH, timeout=10)
    test("4.1 GET /analytics/real", r.status_code == 200, f"status={r.status_code}")
except Exception as e:
    test("4.1 GET /analytics/real", False, str(e))

# Test 4.2: Leads endpoint returns proper format
try:
    r = requests.get(f"{BASE}/api/leads", headers=AUTH, timeout=10)
    data = r.json()
    has_keys = "leads" in data and isinstance(data["leads"], list)
    test("4.2 GET /leads returns {leads: []}", has_keys, f"keys={list(data.keys())[:5]}")
except Exception as e:
    test("4.2 GET /leads format", False, str(e))

# Test 4.3: Intelligence endpoint (needs lead_id)
try:
    # Check if any leads exist
    r = requests.get(f"{BASE}/api/leads", headers=AUTH, timeout=10)
    leads = r.json().get("leads", [])
    if leads:
        lid = leads[0]["id"]
        r2 = requests.get(f"{BASE}/api/leads/{lid}/intelligence", headers=AUTH, timeout=10)
        test("4.3 GET /leads/{id}/intelligence", r2.status_code == 200, f"status={r2.status_code}")
    else:
        test("4.3 GET /leads/{id}/intelligence", True, "No leads yet (skipped)")
except Exception as e:
    test("4.3 GET /leads/{id}/intelligence", False, str(e))

# Test 4.4: Invalid lead ID
try:
    r = requests.get(f"{BASE}/api/leads/999999/intelligence", headers=AUTH, timeout=10)
    test("4.4 Invalid lead ID -> 404", r.status_code == 404)
except Exception as e:
    test("4.4 Invalid lead ID -> 404", False, str(e))

# Test 4.5: Profile/Settings endpoint
try:
    r = requests.get(f"{BASE}/api/settings", headers=AUTH, timeout=10)
    test("4.5 GET /settings", r.status_code == 200, f"status={r.status_code}")
except Exception as e:
    test("4.5 GET /settings", False, str(e))

# Test 4.6: Onboarding options
try:
    r = requests.get(f"{BASE}/api/onboarding/options", timeout=10)
    test("4.6 GET /onboarding/options", r.status_code == 200)
except Exception as e:
    test("4.6 GET /onboarding/options", False, str(e))

# ============================================================
#  MODULE 5 — EMAIL CONFIG
# ============================================================
section("MODULE 5 — EMAIL CONFIGURATION")

# Test 5.1: Get email config
try:
    r = requests.get(f"{BASE}/api/email/config", headers=AUTH, timeout=10)
    test("5.1 GET /email/config", r.status_code == 200, f"status={r.status_code}")
except Exception as e:
    test("5.1 GET /email/config", False, str(e))

# Test 5.2: Save email config
try:
    r = requests.post(f"{BASE}/api/email/config", headers={**AUTH, "Content-Type": "application/json"},
        json={"smtp_host": "smtp.test.com", "smtp_port": 587, "smtp_user": "test@test.com", "smtp_password": "pass", "from_name": "Automated Tester"},
        timeout=10)
    test("5.2 POST /email/config", r.status_code in [200, 422], f"status={r.status_code}")
except Exception as e:
    test("5.2 POST /email/config", False, str(e))

# ============================================================
#  MODULE 6 — DASHBOARD / STATIC
# ============================================================
section("MODULE 6 — DASHBOARD & FRONTEND")

# Test 6.1: index.html
try:
    r = requests.get(f"{BASE}/", timeout=5)
    test("6.1 index.html served", r.status_code == 200 and "html" in r.headers.get("content-type", ""))
except Exception as e:
    test("6.1 index.html served", False, str(e))

# Test 6.2: app.js
try:
    r = requests.get(f"{BASE}/app.js", timeout=5)
    test("6.2 app.js served", r.status_code == 200 and "API_BASE" in r.text)
except Exception as e:
    test("6.2 app.js served", False, str(e))

# Test 6.3: style.css
try:
    r = requests.get(f"{BASE}/style.css", timeout=5)
    test("6.3 style.css served", r.status_code == 200)
except Exception as e:
    test("6.3 style.css served", False, str(e))

# Test 6.4: login.html
try:
    r = requests.get(f"{BASE}/login.html", timeout=5)
    test("6.4 login.html served", r.status_code == 200 and "login" in r.text.lower())
except Exception as e:
    test("6.4 login.html served", False, str(e))

# Test 6.5: Billing plans endpoint
try:
    r = requests.get(f"{BASE}/api/billing/plans", timeout=10)
    test("6.5 GET /billing/plans", r.status_code == 200)
except Exception as e:
    test("6.5 GET /billing/plans", False, str(e))

# ============================================================
#  RAPPORT FINAL
# ============================================================
section("RAPPORT FINAL")
total = len(RESULTS)
passed = sum(1 for v in RESULTS.values() if v)
failed = total - passed
print(f"\n  Total: {total} tests | PASS: {passed} | FAIL: {failed}")
print(f"  Success rate: {round(passed/total*100, 1)}%\n")

if failed > 0:
    print("  FAILED TESTS:")
    for name, ok in RESULTS.items():
        if not ok:
            print(f"    [!] {name}")

print()
