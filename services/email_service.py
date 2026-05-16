import smtplib
import json
import logging
import sqlite3
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from database import DB_PATH

LOG = logging.getLogger(__name__)

class EmailService:
    @staticmethod
    async def send_email(user_id: int, to_email: str, subject: str, body: str) -> bool:
        """Envoie un email via la configuration SMTP de l'utilisateur."""
        conn = sqlite3.connect(DB_PATH)
        try:
            row = conn.execute("SELECT smtp_json FROM users WHERE id=?", (user_id,)).fetchone()
            if not row or not row[0] or row[0] == '{}':
                LOG.error(f"SMTP not configured for user {user_id}")
                return False
                
            smtp_config = json.loads(row[0])
            
            msg = MIMEMultipart()
            msg["From"] = f"{smtp_config.get('from_name', 'LeadScoringPro')} <{smtp_config['smtp_user']}>"
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain"))
            
            # Envoi réel
            with smtplib.SMTP(smtp_config['smtp_host'], int(smtp_config['smtp_port']), timeout=10) as s:
                s.ehlo()
                s.starttls()
                s.login(smtp_config['smtp_user'], smtp_config['smtp_password'])
                s.send_message(msg)
            
            LOG.info(f"Email sent to {to_email} for user {user_id}")
            return True
        except smtplib.SMTPAuthenticationError as e:
            LOG.error(f"SMTP Authentication Error for {to_email}: {e}")
            return False
        except smtplib.SMTPConnectError as e:
            LOG.error(f"SMTP Connection Error for {to_email}: {e}")
            return False
        except Exception as e:
            import traceback
            LOG.error(f"Failed to send email to {to_email}: {type(e).__name__} - {e}")
            LOG.debug(traceback.format_exc())
            return False
        finally:
            conn.close()
