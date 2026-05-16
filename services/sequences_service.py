import sqlite3
import logging
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from database import DB_PATH

LOG = logging.getLogger(__name__)

class SequencesEngine:
    """
    Moteur de campagnes automated Apollo-style.
    Gère les étapes, les délais et les triggers comportementaux.
    """

    SEQUENCE_TEMPLATES = {
        "HIGH_priority": [
            {"step": 1, "day": 0, "channel": "email", "style": "direct"},
            {"step": 2, "day": 3, "channel": "email", "style": "solution_based", "trigger": "no_reply"},
            {"step": 3, "day": 7, "channel": "email", "style": "storytelling", "trigger": "no_reply"}
        ],
        "MEDIUM_priority": [
            {"step": 1, "day": 0, "channel": "email", "style": "solution_based"},
            {"step": 2, "day": 5, "channel": "email", "style": "storytelling", "trigger": "no_reply"}
        ]
    }

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    async def enroll_lead(self, lead_id: int, user_id: int, sequence_type: Optional[str] = None):
        """Inscrit un lead dans une séquence multicanale."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            lead = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
            if not lead:
                LOG.error(f"Lead {lead_id} not found for enrollment.")
                return {"status": "error", "message": "Lead not found"}

            # Choix automatique de la séquence basé sur le score si non spécifié
            if not sequence_type:
                score = lead["final_score"]
                if score >= 80: sequence_type = "HIGH_priority"
                elif score >= 50: sequence_type = "MEDIUM_priority"
                else:
                    return {"status": "skipped", "message": "Score too low for automation"}

            steps = self.SEQUENCE_TEMPLATES.get(sequence_type, [])
            for step in steps:
                scheduled_at = datetime.now() + timedelta(days=step["day"])
                
                # En prod, on appellerait le LLM ici pour générer le body spécifique
                # Pour cet upgrade, on utilise des placeholders
                subject = f"Question about {lead['industry'] or 'your project'}"
                body = f"Hi {lead['contact_name'] or lead['name']}, we noticed your interest in {lead['industry']}..."
                
                conn.execute("""
                    INSERT INTO scheduled_emails (lead_id, user_id, step_number, subject, body, scheduled_at, trigger, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'scheduled')
                """, (lead_id, user_id, step["step"], subject, body, scheduled_at.isoformat(), step.get("trigger", "time")))

            conn.execute("UPDATE leads SET sequence_status='active', sequence_type=? WHERE id=?", (sequence_type, lead_id))
            conn.commit()
            
            LOG.info(f"Lead {lead_id} enrolled in {sequence_type}")
            return {"status": "success", "steps": len(steps)}
            
        except Exception as e:
            LOG.error(f"Enrollment failed: {e}")
            return {"status": "error", "message": str(e)}
        finally:
            conn.close()

    async def process_due_emails(self, smtp_sender_func):
        """
        Tâche de fond pour envoyer les emails dont la date est échue.
        smtp_sender_func: fonction qui prend (to, subject, body) et renvoie bool
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            now = datetime.now().isoformat()
            due = conn.execute("""
                SELECT s.*, l.contact_email, l.feedback_signal 
                FROM scheduled_emails s
                JOIN leads l ON s.lead_id = l.id
                WHERE s.status = 'scheduled' AND s.scheduled_at <= ?
            """, (now,)).fetchall()

            sent_count = 0
            for email in due:
                # Vérification du trigger 'no_reply'
                if email["trigger"] == "no_reply" and email["feedback_signal"] == "positive":
                    # Le lead a répondu (signal positif), on annule les étapes restantes
                    conn.execute("UPDATE scheduled_emails SET status='cancelled' WHERE lead_id=? AND status='scheduled'", (email["lead_id"],))
                    conn.execute("UPDATE leads SET sequence_status='completed' WHERE id=?", (email["lead_id"],))
                    continue

                # Envoi réel
                if email["contact_email"]:
                    success = await smtp_sender_func(email["contact_email"], email["subject"], email["body"])
                    status = "sent" if success else "failed"
                    conn.execute("UPDATE scheduled_emails SET status=?, sent_at=? WHERE id=?", (status, datetime.now().isoformat(), email["id"]))
                    if success: sent_count += 1
                else:
                    conn.execute("UPDATE scheduled_emails SET status='failed' WHERE id=?", (email["id"],))

            conn.commit()
            return sent_count
        except Exception as e:
            LOG.error(f"Process due emails failed: {e}")
            return 0
        finally:
            conn.close()
