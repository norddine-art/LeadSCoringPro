import requests, json
import sys

BASE = "http://127.0.0.1:5051"

# 1. Login to get token
try:
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "audit_1775841828@test.com", "password": "AuditPass123!"})
    token = r.json().get("access_token")
    if not token:
        # Register a new one if it failed
        TEST_EMAIL = "test_autopilot@test.com"
        r = requests.post(f"{BASE}/api/auth/register", json={"email": TEST_EMAIL, "password": "AuditPass123!"})
        r = requests.post(f"{BASE}/api/auth/login", json={"email": TEST_EMAIL, "password": "AuditPass123!"})
        token = r.json().get("access_token")
    print("Token OK")
except Exception as e:
    print(f"Auth error: {str(e)}")
    sys.exit(1)

# 2. Setup Client Profile (needed by v2)
AUTH = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
print("\n--- Setting up client profile (needed for autopilot v2) ---")
profile = {
    "sector": "Tech",
    "region": "global",
    "target_type": "decision_makers",
    "pitch": "We sell SaaS"
}
try:
    r = requests.post(f"{BASE}/api/onboarding/profile", headers=AUTH, json=profile)
    print(f"Profile config: {r.status_code}")
except Exception as e:
    print(f"Profile error: {str(e)}")

# 3. Call Autopilot V2
print("\n--- Calling Autopilot V2 ---")
try:
    r = requests.post(f"{BASE}/api/autopilot/v2/run", headers=AUTH)
    print(f"Status CODE: {r.status_code}")
    print(f"Response: {json.dumps(r.json(), indent=2)}")
except Exception as e:
    print(f"Autopilot crash: {str(e)}")
