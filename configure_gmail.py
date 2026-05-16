import sqlite3
import json
import getpass
from database import DB_PATH

def configure_smtp():
    print("--- Configuration SMTP Gmail pour LeadScoringPro ---")
    print("Note: Utilisez un 'Mot de passe d'application' Google, pas votre mot de passe habituel.")
    
    email = input("Votre adresse Gmail : ").strip()
    app_password = input("Votre mot de passe d'application (16 caractères) : ").strip().replace(" ", "")
    from_name = input("Nom d'affichage (ex: Jean de LeadScoringPro) : ").strip()
    
    smtp_config = {
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_user": email,
        "smtp_password": app_password,
        "from_name": from_name
    }
    
    conn = sqlite3.connect(DB_PATH)
    try:
        # On configure pour l'utilisateur ID 1 par défaut pour le test
        conn.execute("UPDATE users SET smtp_json = ? WHERE id = 1", (json.dumps(smtp_config),))
        conn.commit()
        print("\n✅ Configuration enregistrée avec succès pour l'utilisateur ID 1.")
        print("Paramètres :", json.dumps(smtp_config, indent=2))
    except Exception as e:
        print(f"\n❌ Erreur lors de l'enregistrement : {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    configure_smtp()
