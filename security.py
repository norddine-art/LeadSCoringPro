"""
security.py — Sécurité complète du système
"""
import time, hashlib, secrets, re
from collections import defaultdict
from fastapi import Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os

# ── Rate Limiting (en mémoire) ────────────────────────────────────────────────
_rate_store = defaultdict(list)

def rate_limit(key: str, max_calls: int = 30, window: int = 60) -> bool:
    """Retourne True si la limite est dépassée."""
    now = time.time()
    calls = _rate_store[key]
    _rate_store[key] = [t for t in calls if now - t < window]
    if len(_rate_store[key]) >= max_calls:
        return True
    _rate_store[key].append(now)
    return False

async def rate_limit_middleware(request: Request, call_next):
    ip = request.client.host
    path = request.url.path
    
    # Limits strictes sur auth
    if "/auth/" in path:
        if rate_limit(f"auth:{ip}", max_calls=10, window=60):
            raise HTTPException(429, "Too many requests. Wait 60 seconds.")
    # Limits normales sur l'API
    elif "/api/" in path:
        if rate_limit(f"api:{ip}", max_calls=60, window=60):
            raise HTTPException(429, "Rate limit exceeded.")
    
    response = await call_next(request)
    
    # Headers sécurité
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"
    return response

def sanitize_input(text: str, max_len: int = 500) -> str:
    """Nettoie les inputs utilisateur."""
    if not text:
        return ""
    text = str(text)[:max_len]
    # Supprimer les caractères dangereux
    text = re.sub(r'[<>"\']', '', text)
    text = text.strip()
    return text

def validate_email(email: str) -> bool:
    pattern = r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_password(password: str) -> tuple[bool, str]:
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    return True, "ok"

def setup_security(app):
    """Modifie l'app en place (ne retourne PAS une nouvelle instance)."""
    debug = os.environ.get("DEBUG", "false").lower() == "true"
    if debug:
        allowed_origins = ["*"]
    else:
        raw = os.environ.get("ALLOWED_ORIGINS", "")
        app_url = os.environ.get("APP_URL", "http://localhost:5051")
        allowed_origins = [o.strip() for o in raw.split(",") if o.strip()]
        if app_url not in allowed_origins:
            allowed_origins.append(app_url)
    app.add_middleware(CORSMiddleware, allow_origins=allowed_origins,
                       allow_credentials=True, allow_methods=["GET","POST","PUT","DELETE","PATCH"],
                       allow_headers=["Authorization","Content-Type"])
    app.middleware("http")(rate_limit_middleware)
    # PAS de return app — modification en place
