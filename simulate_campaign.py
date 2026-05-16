#!/usr/bin/env python3
"""
Simulateur de Campagne A/B Emailing (Phase 4)
Génère de fausses données de clics et réponses pour tester le moteur statistique.
"""
import sqlite3
import random
from database import DB_PATH
from rich.console import Console

console = Console()

# Taux de conversion simulés (Réel = c'est ce que l'Ab-testing doit découvrir)
TRUE_CONVERSION = {
    "A_Direct": 0.08,    # 8% reply rate
    "B_Story": 0.25,     # 25% reply rate
    "C_AISlop": 0.02,    # 2% reply rate
    "D_Contrarian": 0.12 # 12% reply rate
}

def simulate_campaign(n_leads=200):
    console.print(f"[bold cyan]🧪 Démarrage de la simulation d'envoi sur {n_leads} prospects...[/bold cyan]")
    
    conn = sqlite3.connect(DB_PATH)
    logs = []
    
    # On choisit aléatoirement entre les deux majeures variantes pour la simu
    variants_to_test = ["A_Direct", "B_Story"]
    
    for i in range(n_leads):
        email = f"lead_{i}@example.com"
        variant = random.choice(variants_to_test)
        
        # Dé « magique » de probabilité
        replied = 1 if random.random() < TRUE_CONVERSION[variant] else 0
        opened = 1 if replied == 1 or random.random() < 0.4 else 0
        
        conn.execute("""
            INSERT INTO campaign_logs (lead_email, variant_name, opened, replied, created_at)
            VALUES (?, ?, ?, ?, datetime('now'))
        """, (email, variant, opened, replied))
        
        logs.append((variant, replied))
        
    conn.commit()
    conn.close()
    
    console.print(f"[green]✓ Campagne terminée. {n_leads} logs générés en base de données.[/green]")

def run_experiment_analysis():
    console.print("\n[bold]🔬 Lancement du The Growth Engine (A/B Test Analysis)...[/bold]")
    
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT variant_name, replied FROM campaign_logs").fetchall()
    conn.close()
    
    data = {"A_Direct": [], "B_Story": []}
    for variant, replied in rows:
        if variant in data:
            data[variant].append(replied)
            
    if len(data["A_Direct"]) == 0 or len(data["B_Story"]) == 0:
        console.print("[red]Pas assez de données pour l'analyse A/B.[/red]")
        return
        
    # Appel de notre Growth Engine
    from growth_engine import check_significance
    results = check_significance(data["A_Direct"], data["B_Story"])
    
    console.print("\n[bold underline]Rapport Statistique (Mann-Whitney U)[/bold underline]")
    console.print(f"Variante A (Contrôle) - A_Direct : {results['control_mean']}% de réponses (N={len(data['A_Direct'])})")
    console.print(f"Variante B (Test) - B_Story : {results['test_mean']}% de réponses (N={len(data['B_Story'])})")
    
    lift_color = "green" if results['lift'] > 0 else "red"
    console.print(f"LIFT Mésuré : [{lift_color}]{results['lift']}%[/{lift_color}] d'amélioration")
    
    p_val_color = "green" if results['p_value'] < 0.05 else "yellow"
    console.print(f"P-Value (Certitude) : [{p_val_color}]{results['p_value']}[/{p_val_color}]")
    
    if results['winner'] == "test":
        console.print("\n🎯 [bold green]CONCLUSION : B_Story EST LE GAGNANT STATISTIQUE ![/bold green]")
        console.print("[dim]Le Growth Engine recommande de basculer 100% de la campagne sur B_Story car p < 0.05.[/dim]")
    elif results['winner'] == "control":
        console.print("\n🎯 [bold green]CONCLUSION : A_Direct EST LE GAGNANT STATISTIQUE ![/bold green]")
    else:
        console.print("\n⚠️ [bold yellow]CONCLUSION : INCONCLUANT[/bold yellow]")
        console.print("[dim]La différence n'est pas statistiquement significative (p >= 0.05). Continuez le test.[/dim]")

if __name__ == "__main__":
    simulate_campaign()
    run_experiment_analysis()
