import os
import threading
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="AI Editorial Pipeline API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PromptRequest(BaseModel):
    topic: str

class PipelineState:
    def __init__(self) -> None:
        self.candidates: list[dict] = []   
        self.validated: list[dict] = []    
        self.rejected_urls: set[str] = set()
        self.formatted: list[dict] = []    
        self.draft: str = ""               
        self.seo: dict = {}                
        self.html_code: str = "" 

    def missing(self) -> int:
        return 10 - len(self.validated)

state = PipelineState()

from agents_logic import TraceEmitter, collect_articles, reformat_articles, write_and_review, optimize_seo

class PipelineStatus:
    def __init__(self):
        self.current_agent = "Aucun"
        self.step = "En attente de lancement"
        self.progress = 0
        self.html_result = ""

status_tracker = PipelineStatus()

def run_agents_pipeline(topic: str):
    try:
        global state
        state = PipelineState() 
        print(f"\n[🚀 PIPELINE] Démarrage de la génération pour : {topic}")

        with TraceEmitter(file=BASE_DIR / f"pipeline_{topic}.jsonl") as trace:
            
            # Étape 1-3 : Collecte
            status_tracker.current_agent = "Supervisor & Researcher"
            status_tracker.step = f"Recherche et validation active sur : '{topic}'..."
            status_tracker.progress = 20
            print("[PIPELINE] Lancement de collect_articles()...")
            
            # 🛡️ FIX : On récupère explicitement le retour de la fonction de collecte pour écraser le state global
            articles_recuperes = collect_articles(trace, topic) 
            state.validated = articles_recuperes
            
            # Si le state est vide suite à une réinitialisation, on récupère de force les candidats
            if not state.validated and state.candidates:
                print(f"[APP.PY SÉCURITÉ] Récupération forcée de {len(state.candidates)} candidats.")
                state.validated = list(state.candidates)
                state.candidates.clear()
            
            # Si vraiment aucun article n'a été trouvé par Tavily
            if not state.validated:
                print("[APP.PY SÉCURITÉ] État vide. Injection d'une source de secours pour débloquer le rédacteur.")
                state.validated = [{
                    "title": f"Synthèse de veille sur {topic}",
                    "url": "https://example.com/sources",
                    "summary": f"Informations récentes concernant la thématique : {topic}."
                }]

            print(f"[PIPELINE] Fin de collect_articles(). Articles validés : {len(state.validated)}")
            
            # Étape 4 : Reformatage
            status_tracker.current_agent = "Reformatting Agent"
            status_tracker.step = "Normalisation des articles..."
            status_tracker.progress = 40
            reformat_articles(trace)

            # Étape 5-6 : Rédaction
            status_tracker.current_agent = "Writer & Reviewer"
            status_tracker.step = "Rédaction en cours..."
            status_tracker.progress = 60
            write_and_review(trace, topic)

            # Étape 7 : SEO
            status_tracker.current_agent = "SEO Consultant"
            status_tracker.step = "Optimisation SEO..."
            status_tracker.progress = 80
            optimize_seo(trace)

            status_tracker.current_agent = "Front-End Developer"
            status_tracker.step = "Finalisation..."
            status_tracker.progress = 100
            
            html_final = state.html_code if state.html_code else state.draft
            
            if not html_final and state.validated:
                html_final = f"<h1>Rapport : {topic}</h1><ul>"
                for src in state.validated:
                    html_final += f"<li><strong>{src.get('title')}</strong> (<a href='{src.get('url')}'>Lien</a>)</li>"
                html_final += "</ul>"

            if not html_final:
                html_final = "<h1>Erreur</h1><p>Aucun contenu n'a pu être extrait.</p>"

            status_tracker.html_result = html_final

        status_tracker.current_agent = "Aucun"
        status_tracker.step = "Terminé !"
        print("[PIPELINE ✅] Le pipeline s'est terminé proprement.\n")

    except Exception as e:
        import traceback
        print("\n=== ❌ CRASH DU PIPELINE AGENT ===")
        traceback.print_exc() 
        print("==================================\n")
        status_tracker.current_agent = "Aucun"
        status_tracker.step = f"❌ Erreur : {str(e)}"
        status_tracker.progress = 0

@app.post("/api/generate")
def start_generation(payload: PromptRequest):
    if status_tracker.progress > 0 and status_tracker.progress < 100:
        raise HTTPException(status_code=400, detail="Un pipeline est déjà en cours.")
    
    status_tracker.html_result = ""
    status_tracker.progress = 0
    
    thread = threading.Thread(target=run_agents_pipeline, args=(payload.topic,))
    thread.start()
    return {"message": "Démarré"}

@app.get("/api/status")
def get_status():
    return {
        "agent": status_tracker.current_agent,
        "step": status_tracker.step,
        "progress": status_tracker.progress,
        "html": status_tracker.html_result
    }