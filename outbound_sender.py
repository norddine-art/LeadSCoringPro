#!/usr/bin/env python3
"""
Outbound Engine (Phase 5)
S'interface avec les vraies API d'envoi d'emails (Instantly/Lemlist).
"""
import os
import smtplib
import sqlite3
from email.mime.text import MIMEText
from datetime import datetime
from rich.console import Console

console = Console()

class OutboundAPI:
    def __init__(self, api_key=None):
        self.api_key = api_key
        # Config SMTP pour l'envoi réel par email
        self.smtp_host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.environ.get("SMTP_PORT", "587"))
        self.smtp_user = os.environ.get("SMTP_USER", "")
        self.smtp_password = os.environ.get("SMTP_PASSWORD", "")
        self.sender_name = os.environ.get("SENDER_NAME", "LeadScoringPro AI")

    def log_to_db(self, email, variant):
        from database import DB_PATH
        conn = sqlite3.connect(DB_PATH)
        conn.execute("""
            INSERT INTO campaign_logs (lead_email, variant_name, opened, replied, created_at)
            VALUES (?, ?, 0, 0, datetime('now'))
        """, (email, variant))
        conn.commit()
        conn.close()

    def send_real_email(self, to, subject, body):
        if not self.smtp_password:
            return False
        
        try:
            msg = MIMEText(body, 'plain')
            msg['Subject'] = subject
            msg['From'] = f"{self.sender_name} <{self.smtp_user}>"
            msg['To'] = to

            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(self.smtp_user, [to], msg.as_string())
            return True
        except Exception as e:
            console.print(f"[red]Erreur SMTP pour {to}: {e}[/red]")
            return False

    def enqueue_sequence(self, lead, message_variant, body):
        email = lead.get('email', 'unknown@domain.com')
        
        # Mode réel si SMTP est configuré
        if self.smtp_password:
            success = self.send_real_email(email, "Collaboration avec LeadScoringPro", body)
            if success:
                self.log_to_db(email, message_variant)
                return True
            return False
        
        # Sinon mode Dry-Run/Simulation
        console.print(f"[dim]\\[Outbound Dry-Run] Message `{message_variant}` envoyé à {email}[/dim]")
        self.log_to_db(email, message_variant)
        return True

def process_outbound_queue(leads):
    console.print("\n[bold magenta]🚀 OUTBOUND ENGINE : Traitement de la file d'attente...[/bold magenta]")
    api = OutboundAPI()
    sent_count = 0
    for l in leads:
        if l.get('priority') == 'high' and l.get('score', 0) >= 65:
            # Récupérer le contenu du message généré par l'Expert Panel
            body = l.get('message', 'Bonjour, je souhaite collaborer avec vous.')
            variant = l.get('expert_variant', 'A_Direct')
            
            success = api.enqueue_sequence(l, variant, body)
            if success:
                sent_count += 1
                
    console.print(f"[green]✓ {sent_count} séquences injectées avec succès.[/green]")
    return sent_count
