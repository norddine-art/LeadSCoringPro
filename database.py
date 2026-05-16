import os
import sqlite3
import json
import logging
from datetime import datetime

LOG = logging.getLogger(__name__)

DB_PATH = "leads.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    
    # Table leads
    conn.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER DEFAULT 1,
            name TEXT,
            email TEXT,
            source TEXT,
            industry TEXT,
            budget TEXT,
            urgency TEXT,
            company_size TEXT,
            need TEXT,
            score REAL,
            priority TEXT,
            message TEXT,
            outreach_status TEXT DEFAULT 'pending',
            messages_json TEXT DEFAULT '{}',
            expert_variant TEXT DEFAULT '',
            expert_score REAL DEFAULT 0,
            created_at TEXT,
            UNIQUE(name, source)
        )
    """)
    
    # Table users
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            plan TEXT DEFAULT 'free',
            api_key TEXT UNIQUE,
            credits INTEGER DEFAULT 10,
            created_at TEXT,
            stripe_customer_id TEXT,
            profile_json TEXT,
            smtp_json TEXT,
            settings_json TEXT,
            client_profile_json TEXT DEFAULT '{}',
            total_ai_cost_usd REAL DEFAULT 0.0
        )
    """)
    
    # Table sessions
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER,
            expires_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    
    # Table pending_upgrades
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_upgrades (
            token TEXT PRIMARY KEY,
            email TEXT,
            plan TEXT,
            created_at TEXT
        )
    """)
    
    # Table campaign_logs
    conn.execute("""
        CREATE TABLE IF NOT EXISTS campaign_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_email TEXT, lead_id INTEGER, variant_name TEXT,
            opened INTEGER DEFAULT 0, replied INTEGER DEFAULT 0, created_at TEXT
        )
    """)
    
    # Table follow_ups
    conn.execute("""
        CREATE TABLE IF NOT EXISTS follow_ups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER, email_subject TEXT, email_body TEXT,
            scheduled_at TEXT, sent_at TEXT, status TEXT DEFAULT 'pending'
        )
    """)
    
    # Table ai_usage_logs
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ai_usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER, model TEXT, tokens_input INTEGER, tokens_output INTEGER,
            cost_usd REAL, operation TEXT, created_at TEXT
        )
    """)

    # Table behavioral_events (Tracking)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS behavioral_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            email_id INTEGER,
            event_type TEXT NOT NULL, 
            -- 'email_open' | 'link_click' | 'reply_received'
            url TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (lead_id) REFERENCES leads(id)
        )
    """)

    # Table ml_feedbacks (Learning Loop)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ml_feedbacks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            signal_type TEXT NOT NULL, -- 'positive' | 'negative'
            lead_score_at_time INTEGER,
            features_snapshot TEXT, -- JSON
            recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Table scheduled_emails (Sequences)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            step_number INTEGER,
            channel TEXT DEFAULT 'email',
            subject TEXT,
            body TEXT,
            scheduled_at DATETIME,
            sent_at DATETIME,
            trigger TEXT DEFAULT 'time',
            status TEXT DEFAULT 'scheduled', 
            -- 'scheduled' | 'sent' | 'failed' | 'cancelled'
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Migration sécurisée : ajouter les colonnes manquantes si elles n'existent pas
    migrations = [
        ("leads",  "user_id INTEGER DEFAULT 1"), # v3.migration
        ("leads",  "outreach_status TEXT DEFAULT 'pending'"), # v3.migration
        ("leads",  "industry TEXT"), # v3.migration
        ("leads",  "message TEXT"), # v3.migration
        ("leads",  "email TEXT"), # v3.migration
        ("leads",  "messages_json TEXT DEFAULT '{}'"), # v3.migration
        ("leads",  "expert_variant TEXT DEFAULT ''"), # v3.migration
        ("leads",  "expert_score REAL DEFAULT 0"), # v3.migration
        ("leads",  "raw_content TEXT"), # v3.migration
        ("leads",  "contact_email TEXT"), # v3.migration
        ("leads",  "contact_linkedin TEXT"), # v3.migration
        ("leads",  "contact_twitter TEXT"), # v3.migration
        ("leads",  "contact_whatsapp TEXT"), # v3.migration
        ("leads",  "contact_website TEXT"), # v3.migration
        ("leads",  "location TEXT"), # v3.migration
        ("leads",  "lead_type TEXT DEFAULT 'individual'"), # v3.migration
        ("leads",  "estimated_budget TEXT"), # v3.migration
        ("leads",  "buying_intent TEXT DEFAULT 'low'"), # v3.migration
        ("leads",  "relevance_reason TEXT"), # v3.migration
        ("leads",  "personalized_hook TEXT"), # v3.migration
        ("leads",  "ai_analyzed INTEGER DEFAULT 0"), # v3.migration
        ("leads",  "email_subject TEXT"), # v3.migration
        ("leads",  "email_body TEXT"), # v3.migration
        ("leads",  "email_approved INTEGER DEFAULT 0"), # v3.migration
        ("leads",  "email_edited INTEGER DEFAULT 0"), # v3.migration
        ("leads",  "score_explanation TEXT"), # v3.migration
        ("leads",  "language TEXT DEFAULT 'en'"), # v3.migration
        ("leads",  "note TEXT"), # v3.migration
        ("users",  "profile_json TEXT"), # v3.migration
        ("users",  "smtp_json TEXT"), # v3.migration
        ("users",  "settings_json TEXT"), # v3.migration
        ("users",  "stripe_customer_id TEXT"), # v3.migration
        ("users",  "api_key TEXT"), # v3.migration
        ("users",  "client_profile_json TEXT DEFAULT '{}'"), # v3.migration
        ("users",  "total_ai_cost_usd REAL DEFAULT 0.0"), # v3.migration
        # Intelligence Engine v2 — 5 Layer columns
        ("leads",  "intent_score REAL DEFAULT 0"),      # v4.ie
        ("leads",  "intent_level TEXT DEFAULT 'low'"),   # v4.ie
        ("leads",  "business_score REAL DEFAULT 0"),     # v4.ie
        ("leads",  "fit_score REAL DEFAULT 0"),          # v4.ie
        ("leads",  "confidence TEXT DEFAULT 'low'"),     # v4.ie
        ("leads",  "detected_signals TEXT"),             # v4.ie (JSON)
        ("leads",  "messages_direct TEXT"),              # v4.ie
        ("leads",  "messages_storytelling TEXT"),        # v4.ie
        ("leads",  "messages_solution TEXT"),            # v4.ie
        ("leads",  "recommended_style TEXT"),            # v4.ie
        ("leads",  "final_score INTEGER DEFAULT 0"),     # v5.apollo
        ("leads",  "company_name TEXT"),                 # v5.apollo
        ("leads",  "updated_at DATETIME"),               # v5.apollo
        ("leads",  "source_url TEXT"),                   # v5.apollo
        ("leads",  "contact_name TEXT"),                 # v5.apollo
        ("leads",  "job_title TEXT"),                    # v5.apollo
        ("leads",  "seniority_level TEXT"),              # v5.apollo
        ("leads",  "email_verified BOOLEAN DEFAULT FALSE"), # v5.apollo
        ("leads",  "annual_revenue_estimate TEXT"),      # v5.apollo
        ("leads",  "funding_stage TEXT"),                # v5.apollo
        ("leads",  "tech_stack TEXT"),                   # v5.apollo (JSON)
        ("leads",  "hiring_signals TEXT"),               # v5.apollo (JSON)
        ("leads",  "enrichment_source TEXT"),            # v5.apollo
        ("leads",  "enrichment_confidence REAL"),        # v5.apollo
        ("leads",  "enriched_at DATETIME"),              # v5.apollo
        ("leads",  "budget_score INTEGER DEFAULT 0"),    # v5.apollo
        ("leads",  "urgency_score INTEGER DEFAULT 0"),   # v5.apollo
        ("leads",  "rating TEXT"),                       # v5.apollo (Excellent/Good/Fair/Not a fit)
        ("leads",  "contributing_factors TEXT"),         # v5.apollo (JSON)
        ("leads",  "sequence_status TEXT DEFAULT 'not_enrolled'"), # v5.apollo
        ("leads",  "sequence_type TEXT"),                # v5.apollo
        ("leads",  "feedback_signal TEXT"),              # v5.apollo
    ]
    for table, col_def in migrations:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")
            LOG.info(f"  Migration: +{col_def.split()[0]} on {table}")
        except:
            pass  # Colonne déjà existante, c'est normal
    
    conn.commit()
    conn.close()

def save_leads(leads, user_id=1):
    conn = sqlite3.connect(DB_PATH)
    saved = 0
    skipped = 0
    for l in leads:
        try:
            # Sérialisation des messages JSON si présents
            messages_json = json.dumps(l.get("messages", {})) if "messages" in l else "{}"
            
            conn.execute("""
                INSERT OR IGNORE INTO leads 
                (user_id, name, email, source, industry, budget, urgency, company_size, need, score, priority, message, messages_json, expert_variant, expert_score, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                user_id,
                l.get("name",""),
                l.get("email",""),
                l.get("source",""),
                l.get("industry",""),
                l.get("budget",""),
                l.get("urgency",""),
                l.get("company_size",""),
                l.get("need",""),
                l.get("score", 0),
                l.get("priority","low"),
                l.get("message",""),
                messages_json,
                l.get("expert_variant", ""),
                l.get("expert_score", 0),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            
            if conn.execute("SELECT changes()").fetchone()[0] > 0:
                saved += 1
            else:
                skipped += 1
        except Exception as e:
            LOG.error(f"DB error: {e}", exc_info=True)
    
    conn.commit()
    conn.close()
    return saved, skipped

def get_stats(user_id=1):
    conn = sqlite3.connect(DB_PATH)
    total = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (user_id,)).fetchone()[0]
    high = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=? AND priority='high'", (user_id,)).fetchone()[0]
    avg_score = conn.execute("SELECT AVG(score) FROM leads WHERE user_id=?", (user_id,)).fetchone()[0] or 0
    conn.close()
    return {
        "total_leads": total,
        "high_priority": high,
        "avg_score": round(avg_score, 1)
    }

def get_all_leads(user_id=1, limit=50):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT * FROM leads 
        WHERE user_id=? 
        ORDER BY score DESC LIMIT ?
    """, (user_id, limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
