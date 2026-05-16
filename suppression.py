"""
Suppression Pipeline (Mocked)
Filtre les leads qui sont déjà clients (HubSpot), concurrents, ou déjà contactés (Instantly).
Basé sur rb2b_suppression_pipeline.py
"""

def run_suppression_pipeline(email, company, domain):
    """
    Check if the lead should be suppressed (ignored).
    Returns (True, reason) if suppressed, (False, "") if allowed.
    """
    if not email:
        return True, "No email"

    email = email.lower()
    domain = domain.lower() if domain else ""
    company = company.lower() if company else ""

    # 1. Blocklist basique (Concurrents, spam)
    blocked_domains = ["gmail.com", "yahoo.com", "test.com", "ycombinator.com"]
    if domain in blocked_domains:
        return True, "Domain in blocklist"

    # 2. Mock: CRM Check (HubSpot)
    # Dans une vraie intégration, on ferait un appel API à HubSpot.
    # Pour l'instant, on simule que "Acme" est déjà client.
    if "acme" in company or "acme.com" in domain:
        return True, "Existing Client in CRM"

    # 3. Mock: Past Outreach Check (Instantly)
    if "alreadycontacted" in email:
        return True, "Recently contacted (Instantly)"

    return False, ""
