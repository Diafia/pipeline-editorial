# 📰 Dashboard Éditorial Multi-Agents

Ce projet implémente une architecture applicative complète (Fullstack) permettant de piloter une équipe d'agents IA autonomes spécialisés dans la recherche, la validation et la rédaction de contenus optimisés pour le SEO.

L'application découpe strictement les responsabilités :

- 🐍 **Le Backend (Python / FastAPI)** gère la logique asynchrone des agents, la communication avec les LLM et le suivi d'état.
- 🟢 **Le Frontend (Node.js)** distribue l'interface graphique utilisateur locale (Dashboard) et interroge l'API en continu.

---

## 🏗️ Structure du Projet

```text
pipeline-editorial/
│
├── backend/
│   ├── app.py                # API FastAPI & Automate d'agents
│   └── requirements.txt      # Dépendances Python isolées
│
├── frontend/
│   ├── public/
│   │   ├── index.html        # Interface utilisateur (Dashboard)
│   │   └── style.css         # Thème graphique du dashboard
│   ├── server.js             # Serveur HTTP local (Node.js)
│   └── package.json          # Dépendances et scripts Node.js
│
└── README.md                 # Le présent guide d'installation
```

🛠️ Prérequis
Avant de commencer, assure-toi d'avoir installé sur ton système :

Python 3.10 ou supérieur

Node.js (v18 ou supérieur) et npm

Une clé API Gemini (Google AI Studio)

Une clé API Tavily (pour la collecte de sources d'actualités)

⚙️ Installation et Configuration

1. Configuration du Backend (FastAPI)
   Ouvre un terminal dans le dossier backend/ :

Bash
cd backend
Crée un environnement virtuel Python et active-le :

Bash

# Sur macOS/Linux

python3 -m venv venv
source venv/bin/activate

# Sur Windows (Command Prompt)

python -m venv venv
venv\Scripts\activate

# Sur Windows (PowerShell)

python -m venv venv
.\venv\Scripts\Activate.ps1
Installe les dépendances requises :

Bash
pip install -r requirements.txt
Crée un fichier .env dans le dossier backend/ :

Extrait de code
GEMINI_API_KEY="TA_CLE_GEMINI_ICI"
TAVILY_API_KEY="TA_CLE_TAVILY_ICI" 2. Configuration du Frontend (Node.js)
Ouvre un second terminal dans le dossier frontend/ :

Bash
cd frontend
Installe les dépendances Node :

Bash
npm install
🏃 Lancement de l'application
Pour faire fonctionner le tableau de bord, tu devez lancer le serveur backend et le serveur frontend simultanément.

Étape 1 : Démarrer l'API Backend (FastAPI)
Dans ton terminal positionné dans backend/ (avec l'environnement virtuel actif) :

Bash
uvicorn app:app --reload --port 8000
Le backend démarre sur : http://localhost:8000

Tu peux accéder à la documentation interactive de l'API sur : http://localhost:8000/docs

Étape 2 : Démarrer le Serveur Frontend (Node.js)
Dans ton terminal positionné dans frontend/ :

Bash
node server.js
Le serveur web local démarre. Ouvre l'adresse affichée dans ton navigateur (généralement http://localhost:3000) pour accéder au Dashboard !

💻 Processus d'utilisation
Rends-toi sur l'interface du Dashboard dans ton navigateur.

Saisis le sujet de ton choix (ex: "intelligence artificielle", "nouvelles technologies", etc.).

Clique sur Générer.

Tu verras s'afficher en direct la progression du pipeline :

Le Superviseur et le Chercheur récupèrent 10 articles pertinents via Tavily.

Les articles sont normalisés puis rédigés sous forme d'article long de presse.

L'article subit un cycle de relecture critique par un agent de révision.

Le Consultant SEO applique les métadonnées optimales.

Une fois l'indicateur à 100 % (Terminé !), ton article complet rédigé avec sa mise en page HTML s'affiche instantanément à l'écran !
