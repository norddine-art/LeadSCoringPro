"""create_test_user.py — Crée un utilisateur de test pour le SaaS"""
import sqlite3
from auth import create_user
from database import init_db

def create_admin():
    init_db()
    try:
        success = create_user("admin@example.com", "admin123", "admin")
        if success:
            print("OK: Test user created: admin@example.com / admin123")
        else:
            print("INFO: User admin@example.com already exists.")
            
        conn = sqlite3.connect("leads.db")
        conn.execute("UPDATE users SET plan='pro', credits=100 WHERE email='admin@example.com'")
        conn.commit()
        conn.close()
        print("OK: Test profile configured (Plan Pro + 100 Credits)")
        
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    create_admin()
