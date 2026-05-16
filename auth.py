import sqlite3, bcrypt, jwt, os, secrets
from datetime import datetime, timedelta
DB_PATH = "leads.db"
JWT_SECRET = os.environ.get("APP_SECRET_KEY", "changez-moi-32-chars-minimum-obligatoire")
JWT_ALGO = "HS256"

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds=12)).decode('utf-8')

def verify_password(raw: str, hashed: str) -> bool:
    try:
        if hashed.startswith("$2b$") or hashed.startswith("$2a$"):
            return bcrypt.checkpw(raw.encode('utf-8'), hashed.encode('utf-8'))
        # Fallback migration SHA-256 legacy
        import hashlib
        return hashlib.sha256(raw.encode()).hexdigest() == hashed
    except: return False

def create_token(user_id: int, email: str) -> str:
    payload = {"sub": str(user_id), "email": email,
               "exp": datetime.utcnow() + timedelta(days=30), "iat": datetime.utcnow()}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)

def verify_token(token: str) -> dict | None:
    try:
        data = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        conn = sqlite3.connect(DB_PATH)
        user = conn.execute(
            "SELECT id, email, plan, credits FROM users WHERE id=?", (int(data["sub"]),)
        ).fetchone()
        conn.close()
        if not user: return None
        return {"id": user[0], "email": user[1], "plan": user[2], "credits": user[3]}
    except: return None

def create_user(email: str, password: str, plan: str = "free") -> dict:
    conn = sqlite3.connect(DB_PATH)
    credits_map = {"free": 10, "pro": 500, "agency": 9999}
    try:
        conn.execute(
            "INSERT INTO users (email, password_hash, plan, credits, created_at) VALUES (?,?,?,?,?)",
            (email, hash_password(password), plan, credits_map.get(plan, 10), datetime.now().isoformat())
        )
        conn.commit()
        user_id = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()[0]
        return {"success": True, "access_token": create_token(user_id, email)}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally: conn.close()

def login(email: str, password: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    user = conn.execute(
        "SELECT id, password_hash, plan, credits FROM users WHERE email=?", (email,)
    ).fetchone()
    conn.close()
    if not user or not verify_password(password, user[1]):
        return {"success": False, "error": "Email ou mot de passe incorrect"}
    return {"success": True, "access_token": create_token(user[0], email),
            "token": create_token(user[0], email),
            "plan": user[2], "credits": user[3]}

def init_auth_db():
    pass  # Tables créées dans database.py::init_db()

def get_user_stats(user_id: int) -> dict:
    conn = sqlite3.connect(DB_PATH)
    user = conn.execute("SELECT email, plan, credits, created_at FROM users WHERE id=?", (user_id,)).fetchone()
    count = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (user_id,)).fetchone()[0]
    conn.close()
    return {"email": user[0], "plan": user[1], "credits": user[2], "created_at": user[3], "leads_scraped": count}

def consume_credit(user_id: int) -> bool:
    conn = sqlite3.connect(DB_PATH)
    credits = conn.execute("SELECT credits FROM users WHERE id=?", (user_id,)).fetchone()
    if not credits or credits[0] <= 0: conn.close(); return False
    conn.execute("UPDATE users SET credits=credits-1 WHERE id=?", (user_id,))
    conn.commit(); conn.close(); return True
