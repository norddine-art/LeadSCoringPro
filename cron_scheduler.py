import asyncio
import logging
import time
from services.sequences_service import SequencesEngine
from services.email_service import EmailService

# Config logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] cron_scheduler: %(message)s"
)
LOG = logging.getLogger(__name__)

async def run_scheduler():
    """
    Tache Cron simplifiée : s'exécute en boucle toutes les 60 secondes.
    Dans un environnement de production, cela serait géré par Celery Beat ou un cron system.
    """
    engine = SequencesEngine()
    email_service = EmailService()
    
    LOG.info("Starting Apollo-Grade Cron Scheduler...")
    
    while True:
        try:
            # On définit une fonction lambda qui capture le user_id implicitement
            # En réalité, process_due_emails devra être adapté pour gérer plusieurs utilisateurs
            # Pour v3, on passe une fonction qui gère l'envoi
            
            async def smtp_wrapper(to, subject, body, user_id=1): # Default to user 1 for now
                return await email_service.send_email(user_id, to, subject, body)

            sent = await engine.process_due_emails(smtp_wrapper)
            if sent > 0:
                LOG.info(f"Cron cycle completed: {sent} emails sent.")
            
        except Exception as e:
            LOG.error(f"Error in cron cycle: {e}")
            
        await asyncio.sleep(60)

if __name__ == "__main__":
    try:
        asyncio.run(run_scheduler())
    except KeyboardInterrupt:
        LOG.info("Cron Scheduler stopped by user.")
