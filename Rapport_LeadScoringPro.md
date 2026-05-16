# 🎯 LeadScoringPro : Rapport de Présentation Professionnel

## 1. Résumé Exécutif
**LeadScoringPro** est une plateforme SaaS de pointe spécialisée dans l'automatisation de la prospection commerciale B2B (Outreach). En s'appuyant sur l'Intelligence Artificielle générative et l'analyse de données OSINT, le système identifie, qualifie et permet de contacter des prospects stratégiques avec un niveau de personnalisation inégalé, transformant ainsi le processus de vente manuel en une machine de génération de revenus prévisible.

---

## 2. Vision et Objectifs
### La Problématique
La prospection B2B traditionnelle est chronophage, souvent peu ciblée, et souffre de faibles taux de conversion en raison du manque de personnalisation des messages "à froid".

### La Solution LeadScoringPro
Offrir un agent commercial autonome capable de :
- Scanner l'internet en temps réel (Reddit, HackerNews, Product Hunt, sites régionaux).
- Comprendre l'intention d'achat via le traitement du langage naturel (NLP).
- Prioriser les opportunités grâce à un moteur de scoring multi-critères.
- Rédiger des approches commerciales ultra-ciblées pour maximiser les réponses.

---

## 3. Architecture Technique
Le projet repose sur une architecture moderne de type **Single Page Application (SPA)**, optimisée pour la performance et la scalabilité.

- **Frontend (Client-side)** : 
    - JavaScript Vanilla & HTML5.
    - Styling : CSS moderne avec un thème **Dark Premium** inspiré par "RichPath".
    - IA : Intégration de **Puter.js** pour l'exécution locale de modèles Claude (Anthropic), garantissant zéro coût API côté serveur.
- **Backend (API)** : 
    - Framework **FastAPI** (Python 3.9+) pour une gestion asynchrone ultra-rapide.
    - Authentification sécurisée via **JWT Tokens**.
- **Base de Données** : 
    - **SQLite** avec SQLAlchemy : une base de données performante gérant les utilisateurs, les leads, les crédits et les configurations SMTP.

---

## 4. Le Moteur de Scoring (Core Intelligence)
L'innovation centrale réside dans l'algorithme de scoring (0 à 100) qui fusionne quatre dimensions :

1.  **Keyword Score (30%)** : Analyse des mots-clés "High Value" (ex: "chercher prestataire", "besoin de solution").
2.  **Business Score (30%)** : Évaluation des signaux de budget (taille d'entreprise, urgence exprimée).
3.  **ML Predictor (30%)** : Modèle de Machine Learning (GradientBoosting) qui compare le lead aux succès historiques du secteur.
4.  **Context/Source Bonus (10%)** : Fiabilité de la source de donnée identifiée.

> [!NOTE]
> Les leads avec un score **> 65** sont marqués comme **🔥 Priorité Haute**, incitant l'utilisateur à agir immédiatement.

---

## 5. Le Pipeline "Autopilot V2" (Temps Réel)
Contrairement aux outils classiques qui traitent les données par lots (batch processing), LeadScoringPro utilise un flux asynchrone :
1.  **Scraping** : L'IA identifie des leads sur plusieurs plateformes simultanément.
2.  **Analyse IA immédiate** : Dès qu'un lead est trouvé, Claude analyse le texte brut pour extraire l'industrie, le besoin et rédiger un "personalized hook".
3.  **Affichage Dynamique** : Le tableau de bord se met à jour en temps réel. L'utilisateur voit le lead apparaître avec son score et son brouillon d'email avant même que le scraper n'ait fini son travail global.
4.  **Persistance** : Sauvegarde automatique en base de données avec gestion des doublons (Upsert).

---

## 6. Composantes SaaS et Expérience Utilisateur
### Gestion Commerciale
- **Système de Crédits** : Chaque action (analyse IA, envoi d'email) débite des crédits utilisateur.
- **Plans Freemium** : Gestion de trois niveaux (Free, Pro, Agency) via une intégration Stripe.
- **Système SMTP** : L'utilisateur connecte son propre serveur (Gmail, Outlook, Custom) pour envoyer les emails directement depuis la plateforme.

### Design et Esthétique
L'interface a été conçue pour inspirer la confiance et la modernité :
- **Dark Mode Profond** : Fond `#080808` pour réduire la fatigue visuelle.
- **Accentuation Orange-Rouge** : Couleur `#E8532E` pour les actions critiques et le branding.
- **Typographie Contrastée** : Utilisation de "Playfair Display" pour un aspect luxueux et "Inter" pour la lisibilité des données.

---

## 7. Roadmap et Évolutions
- **Intégration Webhooks** : Réception de leads en temps réel via des sources externes.
- **Module d'Expertise Marketing** : Intégration de bibliothèques de compétences spécialisées pour affiner la rédaction des emails selon le secteur.
- **Statistiques Avancées** : Graphiques de vélocité de pipeline et analyse de taux de conversion.

---
**LeadScoringPro — Transformer les données brutes en opportunités commerciales.**
