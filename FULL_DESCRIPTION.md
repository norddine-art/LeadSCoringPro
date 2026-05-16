# 🎯 LeadScoringPro v3 — Spécification Complète du Système

**LeadScoringPro** est une plateforme SaaS (Software as a Service) industrielle conçue pour automatiser l'intégralité du pipeline de vente B2B : du scraping de données multi-sources à l'outreach ultra-personnalisé via IA.

Ce document sert de **Source de Vérité** pour tout agent IA ou développeur souhaitant comprendre, maintenir ou faire évoluer le système.

---

## 🛠️ Stack Technique

- **Backend** : FastAPI (Python 3.9+) — Gestion asynchrone des requêtes, typage fort avec Pydantic.
- **Frontend** : Vanilla JavaScript (ES6+) / CSS / HTML5 — SPA (Single Page Application) avec architecture "Mobile-First" et "Glassmorphism".
- **Base de Données** : SQLite — Stockage local robuste avec un système de migration automatique (`database.py`).
- **Sécurité** : 
    - Auth : JWT (JSON Web Tokens) + Bcrypt pour le hachage des mots de passe (`auth.py`).
    - Middleware : CORS filtré par environnement, Rate Limiting intelligent, et Sanitization des entrées (`security.py`).
- **Intelligence Artificielle** :
    - Multi-Provider : Support natif d'OpenAI (GPT-4o) et Grok (X.com) via un dispatcher central (`ai_analyzer.py`).
    - Client-Side IA : Intégration de **Puter.js** pour offrir des fonctionnalités IA gratuites côté client (Claude-3.5) sans frais backend.

---

## 🏗️ Architecture des Fichiers Clés

### 1. Cœur de l'Application
- `api.py` : Point d'entrée principal. Contient toutes les routes FastAPI, la logique de routage SPA (catch-all) et la gestion des exceptions.
- `database.py` : Initialise la base `leads.db`, définit les schémas et gère les migrations de colonnes automatiques.
- `auth.py` : Logique d'authentification, génération de tokens, et gestion du système de crédits par utilisateur.

### 2. Le Pipeline d'Intelligence Lead (Moteur de Tri)
- `scraper_regional.py` : Moteur de scraping asynchrone qui dispatch les requêtes vers diverses sources (Reddit, Bayt, Wamda, HackerNews) selon la région cible du client.
- `ai_analyzer.py` : Le cerveau. Analyse l'intention d'achat (`buying_intent`), calcule le score (0-100) et crée une accroche personnalisée (`hook`).
- `client_profile.py` : Gère le profil de vente du client (secteur, région cible, pitch) qui sert de "contexte" à l'IA pour le tri.

### 3. Outreach & Automation
- `llm_messenger.py` : Génère des brouillons d'emails ultra-personnalisés en utilisant le contexte du prospect et le pitch du vendeur.
- `outbound_sender.py` : Moteur d'envoi SMTP asynchrone avec support des mots de passe d'application et TLS.

### 4. Couche SaaS & Business
- `stripe_billing.py` : Intégration des plans (Free, Pro, Agency) et gestion des webhooks de paiement.
- `app.log` : Journal complet des opérations (erreurs API, coûts IA, succès de scraping).

---

## 🧠 Cycle de Vie d'un Lead (Le Pipeline)

1.  **Onboarding** : L'utilisateur configure son secteur (ex: "SaaS SEO") et sa région (ex: "Europe").
2.  **Scraping** : Le système lance des workers asynchrones qui récupèrent des posts récents et des données d'entreprises.
3.  **Analyse IA** :
    - L'IA lit le texte brut.
    - Elle évalue si le prospect a un besoin immédiat.
    - Elle génère un score et un motif de pertinence.
4.  **Outreach** : Si le lead est qualifié (>70%), un email personnalisé est rédigé.
5.  **Dashboard** : L'utilisateur approuve ou édite le message avant l'envoi final via son SMTP.

---

## ⚙️ Configuration de l'Environnement (.env)

Le projet nécessite les variables suivantes pour fonctionner à 100% :
- `LLM_PROVIDER` : "grok" ou "openai".
- `GROK_AUTH_TOKEN` : Token de session pour l'utilisation gratuite de Grok.
- `OPENAI_API_KEY` : Clé API pour le mode premium.
- `APIFY_TOKEN` : Requis pour les scrapers avancés (Google Maps, LinkedIn).
- `APP_URL` : URL de base (ex: http://localhost:5051).
- `DEBUG` : "true" pour désactiver les restrictions CORS strictes en développement.

---

## 🚀 Notes pour les Développeurs / Agents IA

- **Routage SPA** : Contrairement à une API classique, `api.py` contient une route catch-all `@app.get("/{full_path:path}")` qui doit toujours rester à la FIN du fichier pour ne pas intercepter les appels API `/api/*`.
- **Migrations DB** : Si vous ajoutez une colonne à la table `leads`, ajoutez-la simplement dans la liste `migrations` de `database.py`. Elle sera créée au prochain démarrage.
- **Puter.js** : Utilisé dans `dashboard/app.js`. Il permet au frontend de demander une analyse IA gratuite. Assurez-vous que l'UI gère bien l'aspect asynchrone de Puter.

---

> [!IMPORTANT]
> Ce projet est conçu pour être modulaire. Pour ajouter une nouvelle source de leads, il suffit de créer un scraper dans `scraper_regional.py` et de l'ajouter dans le dictionnaire `REGIONS` de `client_profile.py`.
