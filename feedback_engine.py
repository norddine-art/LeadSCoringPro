"""feedback_engine.py — A/B Testing et Tracking de performance des campagnes"""
import sqlite3, json, logging
from datetime import datetime
from database import DB_PATH

LOG = logging.getLogger(__name__)

def track_event(lead_email: str, event_type: str, variant: str = "A"):
    """Enregistre une ouverture (open) ou une réponse (reply)."""
    conn = sqlite3.connect(DB_PATH)
    try:
        if event_type == "open":
            conn.execute("""
                UPDATE campaign_logs SET opened = opened + 1 
                WHERE lead_email = ? AND variant_name = ?
            """, (lead_email, variant))
        elif event_type == "reply":
            conn.execute("""
                UPDATE campaign_logs SET replied = replied + 1 
                WHERE lead_email = ? AND variant_name = ?
            """, (lead_email, variant))
        conn.commit()
    except Exception as e:
        LOG.error(f"Feedback error: {e}")
    finally:
        conn.close()

def get_campaign_stats(user_id: int):
    """Calcule les taux d'ouverture et de réponse par variante."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # On récupère les logs liés aux leads de cet utilisateur
    query = """
        SELECT variant_name, 
               COALESCE(SUM(opened), 0) as total_opens, 
               COALESCE(SUM(replied), 0) as total_replies, 
               COUNT(*) as total_sent
        FROM campaign_logs
        JOIN leads ON campaign_logs.lead_id = leads.id
        WHERE leads.user_id = ?
        GROUP BY variant_name
    """
    try:
        rows = conn.execute(query, (user_id,)).fetchall()
    except Exception as e:
        LOG.error(f"Campaign stats query error: {e}")
        conn.close()
        return []
    conn.close()

    stats = []
    for r in rows:
        d = dict(r)
        total_sent = d.get("total_sent", 0) or 0
        total_opens = d.get("total_opens", 0) or 0
        total_replies = d.get("total_replies", 0) or 0
        d["open_rate"] = round((total_opens / total_sent * 100), 1) if total_sent > 0 else 0.0
        d["reply_rate"] = round((total_replies / total_sent * 100), 1) if total_sent > 0 else 0.0
        stats.append(d)
    return stats if stats else [{"variant_name": "A", "total_opens": 0, "total_replies": 0, "total_sent": 0, "open_rate": 0.0, "reply_rate": 0.0}]

def init_log_entry(lead_id: int, lead_email: str, variant: str = "A"):
    """Initialise une entrée lors de l'envoi d'un mail."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO campaign_logs (lead_id, lead_email, variant_name, created_at)
        VALUES (?, ?, ?, ?)
    """, (lead_id, lead_email, variant, datetime.now().isoformat()))
    conn.commit()
    conn.close()


def log_feedback_signal(lead_id: int, signal_type: str):
    """Intelligence Engine v2 — Log feedback signal pour l'apprentissage futur.
    signal_type: 'reply_received' | 'no_reply_30d' | 'opened' | 'clicked'
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        # Logger l'événement
        conn.execute("""
            INSERT INTO campaign_logs (lead_id, lead_email, variant_name, created_at)
            VALUES (?, ?, ?, ?)
        """, (lead_id, f"feedback_{signal_type}", signal_type, datetime.now().isoformat()))

        # Mettre à jour le statut du lead si reply
        if signal_type == "reply_received":
            conn.execute(
                "UPDATE leads SET outreach_status='replied' WHERE id=?", (lead_id,)
            )
        conn.commit()
        LOG.info(f"Feedback logged: lead={lead_id}, type={signal_type}")
    except Exception as e:
        LOG.error(f"Feedback log error: {e}")
    finally:
        conn.close()
