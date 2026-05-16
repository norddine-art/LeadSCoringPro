# 🎯 LeadScoringPro v3 — Automation SaaS d'Outreach IA

**LeadScoringPro** est une plateforme SaaS complète qui transforme le chaos des données OSINT en un canal de vente prévisible. Le système automatise le scraping, le scoring intelligent par IA et l'envoi personnalisé d'emails.

---

## 🚀 Fonctionnalités Clés

- **Scraping Régional Asynchrone** : Recherche de leads sur Reddit, Bayt, Wamda, HackerNews, etc.
- **Scoring IA Sémantique** : Analyse de l'intention d'achat et attribution d'un score (0-100) via OpenAI ou Grok.
- **Outreach Personnalisé** : Génération automatique d'emails basés sur le contexte réel du prospect.
- **Dashboard Type "Command Center"** : Interface moderne pour piloter votre prospection.
- **Multi-Provider AI** : Dispatcher intelligent entre Grok (gratuit/X.com) et OpenAI (premium).
- **Client-Side AI (Puter.js)** : Intégration de Claude-3.5 directement dans le navigateur pour des analyses gratuites.

---

## 🛠️ Installation Rapide

1. **Cloner et Installer** :
   ```bash
   pip install -r requirements_updated.txt
   ```

2. **Configurer l'Environnement** :
   Copiez `.env.example` vers `.env` et remplissez vos clés (OpenAI, Grok, Apify).

3. **Lancer le Serveur** :
   ```bash
   python api.py
   ```

4. **Accéder au SaaS** :
   Ouvrez [http://localhost:5051](http://localhost:5051) dans votre navigateur.

---

## 📚 Documentation Détaillée

Pour une compréhension approfondie de l'architecture, du schéma de base de données et du fonctionnement interne de l'IA (destiné aux développeurs et agents IA), consultez le fichier de spécification :

👉 **[FULL_DESCRIPTION.md](FULL_DESCRIPTION.md)**

---

## 📂 Structure du Projet

- `api.py` : Cœur de l'API FastAPI et routage SPA.
- `ai_analyzer.py` : Dispatcher IA et analyse d'intention.
- `scraper_regional.py` : Moteur de découverte de leads par région.
- `dashboard/` : Interface utilisateur (HTML/JS/CSS).
- `database.py` : Gestion SQLite et migrations.

---

> [!NOTE]
> Ce projet est en version **v3.0 (Production-Ready)**. Il inclut un système complet de gestion d'abonnements (Stripe) et de crédits.
