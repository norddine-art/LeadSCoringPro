"""
LeadScoringPro — Phase 5 : Autopilot & Full Production
Système autonome de prospection B2B avec OSINT, Expert Panel AI et Outbound Automation.
"""

import argparse
import logging
import time
from http.server import HTTPServer
from rich.console import Console
from rich.panel import Panel
import json

from database import init_db, get_stats, save_leads
from webhook_server import RB2BWebhookHandler, process_visitor
from scraper import AutonomousScraper
from outbound_sender import process_outbound_queue
from scorer import retrain_from_database
from billing import BillingSystem

console = Console()
logging.basicConfig(level=logging.INFO, format="%(message)s")

def serve_webhook(port=4100):
    console.print(f"\n[bold green]🚀 Serveur Webhook LeadScoringPro démarré sur le port {port}[/bold green]")
    console.print("[dim]En attente des visiteurs RB2B...[/dim]")
    server = HTTPServer(("0.0.0.0", port), RB2BWebhookHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()

def run_autopilot(limit=10, user_email='admin@leadscoringpro.ai'):
    """
    Boucle de Prospection Autonome (Phase 5)
    """
    console.print(Panel.fit("[bold magenta]🤖 MODE AUTOPILOTE ACTIVÉ (Production)[/bold magenta]", border_style="magenta"))
    
    # 1. Vérification Billing
    billing = BillingSystem()
    if not billing.check_usage_limit(user_email, current_count=0): # On pourrait compter les leads du jour ici
        return

    # 2. Scraping Réel (OSINT)
    scraper = AutonomousScraper()
    raw_leads = scraper.scrape_real_leads(limit=limit)
    
    if not raw_leads:
        console.print("[yellow]Aucun nouveau projet détecté sur le web pour le moment.[/yellow]")
        return

    # 2. Traitement Intelligent (Scoring + AI Expert Message)
    console.print(f"[cyan]🧠 Analyse de {len(raw_leads)} prospects avec le pipeline IA...[/cyan]")
    processed_leads = []
    for l in raw_leads:
        # On simule un format compatible avec le webhook pour réutiliser la logique process_visitor
        visitor_sim = {
            "email": l["email"],
            "person": {"name": l["name"]},
            "company": {"name": l["company"]},
            "source": l["source"],
            "metadata": {"industry": l["industry"]},
            "pages_visited": ["pricing"] # On simule une intention élevée pour les tests OSINT
        }
        res = process_visitor(visitor_sim)
        if res["status"] == "enrolled":
            processed_leads.append(res["lead"])
            
    # 4. Envoi Outbound Automatique
    if not processed_leads:
        console.print("[yellow]Aucun lead n'a atteint le seuil de priorité haute pour l'envoi.[/yellow]")
    else:
        process_outbound_queue(processed_leads)
    
    # 5. Ré-entraînement du Machine Learning (Boucle fermée)
    console.print("[cyan]📈 Analyse des signaux de conversion pour le ré-entraînement...[/cyan]")
    success = retrain_from_database()
    if success:
        console.print("[green]✓ Modèle ML mis à jour avec les données de performance réelles.[/green]")
    else:
        console.print("[dim]Phase d'accumulation de données : pas encore assez de retours pour ré-entraîner.[/dim]")

    # 6. Rapport Final
    display_summary()

def display_summary():
    from database import get_all_leads as db_get_all_leads
    from reporter import export_csv, generate_html_report
    from rich.table import Table
    from rich import box
    
    all_leads = db_get_all_leads()
    stats = get_stats()
    
    table = Table(title="\n🏆 Dashboard de Production : Top Prospects", box=box.ROUNDED, border_style="cyan")
    table.add_column("Nom/Projet", style="white", width=30)
    table.add_column("Email (OSINT)", style="dim")
    table.add_column("Score", style="bold green", justify="right")
    table.add_column("Variante IA Gagnante")
    
    for l in all_leads[:10]:
        variant = l.get("expert_variant", "N/A")
        table.add_row(l["name"][:30], l["email"], str(l["score"]), f"{variant} ({l.get('expert_score')} pts)")
    
    console.print(table)
    
    console.print("\n[bold]📤 Rapports de session générés :[/bold]")
    csv_path = export_csv(all_leads)
    html_path = generate_html_report(all_leads, stats)
    console.print(f"   ✓ CSV  → {csv_path}")
    console.print(f"   ✓ HTML → {html_path}")

def main():
    console.print(Panel.fit(
        "[bold cyan]🎯 LeadScoringPro[/bold cyan] [dim]— Phase 5 : Autopilot[/dim]\n"
        "[dim]OSINT Scraper · Expert Panel · Outbound · Billing[/dim]",
        border_style="cyan"
    ))
    
    init_db()
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-autopilot", action="store_true", help="Lancer la boucle de prospection complète")
    parser.add_argument("--serve", action="store_true", help="Lancer le serveur webhook")
    parser.add_argument("--port", type=int, default=4100)
    parser.add_argument("--limit", type=int, default=10, help="Nombre de leads à scraper")
    args = parser.parse_args()
    
    if args.run_autopilot:
        run_autopilot(limit=args.limit)
    elif args.serve:
        serve_webhook(args.port)
    else:
        console.print("[yellow]Utilisation : python main.py --run-autopilot (Prospection) ou --serve (Webhook)[/yellow]")

if __name__ == "__main__":
    main()
