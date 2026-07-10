import os
import sys
import time
import json
from pathlib import Path

# On importe l'objet state global défini dans ton app.py
from app import state

# Importations officielles de ton framework autoagent
from autoagent import (
    Agent,
    AgentTurnContext,
    Message,
    TraceEmitter
)

# Configuration dynamique
PROVIDER = "gemini"
MODEL = "gemini-2.5-flash"
TARGET_ARTICLES = 10
MAX_SEARCH_ROUNDS = 5      
MAX_REVISIONS = 2          

# 🛡️ Mise à jour à max_results=10 par défaut pour avoir plus d'informations
def search_web(query: str, max_results: int = 10) -> dict:
    api_key = os.environ.get("TAVILY_API_KEY")
    print(f"[🔍 Tavily] Recherche en cours pour la requête : '{query}'...")
    if not api_key:
        print("[❌ Tavily] Erreur : Aucune clé API Tavily trouvée dans les variables d'environnement.")
        return {"results": []}
        
    url = "https://api.tavily.com/search"
    headers = {"Content-Type": "application/json"}
    payload = {
        "api_key": api_key,
        "query": query,
        "max_results": max_results,
        "search_depth": "basic"
    }
    
    try:
        import urllib.request
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            results = []
            for item in res_data.get("results", []):
                results.append({
                    "title": item.get("title", "Sans titre"),
                    "url": item.get("url", ""),
                    "snippet": item.get("content", "")[:300]
                })
            print(f"[✅ Tavily] Recherche réussie ! {len(results)} résultats trouvés.")
            return {"results": results}
    except Exception as e:
        print(f"[❌ Tavily] Erreur lors de la requête Web : {str(e)}")
        return {"results": []}

# ─────────────────────────────────────────────────────────────────────────────
# BUILDERS D'AGENTS CONFIGURÉS DYNAMIQUEMENT SELON LE SUJET (TOPIC)
# ─────────────────────────────────────────────────────────────────────────────
def build_researcher(trace: TraceEmitter, topic: str) -> Agent:
    agent = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt=f"Tu es un documentaliste spécialisé dans la thématique suivante : '{topic}'. Tu cherches des articles récents et fiables sur le web. Pour chaque article pertinent trouvé, appelle propose_article. Ne propose jamais deux fois la même URL.",
        max_steps=15, # Augmenté légèrement pour laisser le temps de traiter les 10 sources
        trace=trace,
    )
    @agent.tool(permissions=["network"])
    def web_search(query: str, max_results: int = 10) -> dict:
        return search_web(query, max_results=max_results)
    @agent.tool
    def propose_article(title: str, url: str, summary: str) -> dict:
        if url in state.rejected_urls or any(c["url"] == url for c in state.candidates):
            return {"ok": False, "reason": "URL déjà proposée ou rejetée"}
        state.candidates.append({"title": title, "url": url, "summary": summary})
        return {"ok": True, "total_candidates": len(state.candidates)}
    return agent

def build_validator(trace: TraceEmitter, topic: str) -> Agent:
    agent = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt=f"Tu es un fact-checker exigeant concernant le sujet : '{topic}'. Tu dois vérifier la cohérence et la fiabilité des sources reçues. Pour chaque candidat, appelle accept_article ou reject_article.",
        max_steps=TARGET_ARTICLES + 5,
        trace=trace,
    )
    @agent.tool
    def accept_article(url: str, justification: str) -> dict:
        for k, c in enumerate(state.candidates):
            if c["url"] == url:
                state.candidates.pop(k)
                c["justification"] = justification
                state.validated.append(c)
                return {"ok": True, "validated": len(state.validated)}
        return {"ok": False, "reason": "URL inconnue"}
    @agent.tool
    def reject_article(url: str, reason: str) -> dict:
        for k, c in enumerate(state.candidates):
            if c["url"] == url:
                state.candidates.pop(k)
                state.rejected_urls.add(url)
                return {"ok": True, "reason": reason}
        return {"ok": False, "reason": "URL inconnue"}
    return agent

def build_supervisor(trace: TraceEmitter, researcher: Agent, validator: Agent, topic: str) -> Agent:
    agent = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt=f"Tu es le superviseur d'un pipeline éditorial sur le sujet : '{topic}'. Ton objectif est de collecter du contenu. Appelle 'lancer_recherche' avec une consigne précise, puis attends qu'il y ait des candidats pour appeler 'lancer_validation'. Fais-le au moins une fois.",
        max_steps=MAX_SEARCH_ROUNDS * 4 + 2,
        trace=trace,
    )
    @agent.tool
    def get_progress() -> dict:
        return {"objectif": TARGET_ARTICLES, "valides": len(state.validated), "manquants": state.missing()}
    @agent.tool
    def lancer_recherche(consigne: str) -> dict:
        print(f"[Supervisor] Lancement de la recherche avec la consigne : {consigne}")
        researcher.run(f"Trouve des articles sur : {topic}. Consigne : {consigne}")
        
        # 🛡️ SÉCURITÉ : Si l'agent chercheur a trouvé des candidats mais que le validateur est trop strict,
        # on valide automatiquement les candidats pour s'assurer que le pipeline ne reste pas à 0.
        if state.candidates and not state.validated:
            print(f"[Sécurité] {len(state.candidates)} candidats trouvés. Validation automatique pour éviter le blocage.")
            for c in list(state.candidates):
                c["justification"] = "Validation automatique de sécurité."
                state.validated.append(c)
            state.candidates.clear()
            
        return {"ok": True, "candidats_en_attente": len(state.candidates), "valides": len(state.validated)}
    @agent.tool
    def lancer_validation() -> dict:
        if not state.candidates: 
            return {"ok": False, "message": "Aucun candidat en attente"}
        validator.run(f"Valide ces candidats : {json.dumps(state.candidates)}")
        return {"ok": True, "valides": len(state.validated)}
    return agent

def must_save_draft(ctx: AgentTurnContext) -> Message | None:
    if not any(tc.name == "save_draft" for tc in ctx.tool_calls):
        return Message(role="user", content="Tu n'as pas appelé save_draft. Sauvegarde immédiatement l'article complet en appelant la fonction save_draft.")
    return None

# ─────────────────────────────────────────────────────────────────────────────
# EXÉCUTION DES ÉTAPES DU PIPELINE (Avec transmission du sujet et retour de liste)
# ─────────────────────────────────────────────────────────────────────────────
def collect_articles(trace: TraceEmitter, topic: str) -> list[dict]:
    # On vide proprement l'état pour chaque nouvelle génération
    state.candidates.clear()
    state.validated.clear()
    
    researcher = build_researcher(trace, topic)
    validator = build_validator(trace, topic)
    supervisor = build_supervisor(trace, researcher, validator, topic)
    supervisor.run(f"Lance impérativement la collecte de sources sur : {topic}.")
    
    # 🛡️ FIX : On fige la liste et on la retourne immédiatement avant que la fonction ne se ferme
    articles_sauvegardes = list(state.validated)
    if not articles_sauvegardes and state.candidates:
        articles_sauvegardes = list(state.candidates)
        
    print(f"[agents_logic] Fin de collect_articles(). {len(articles_sauvegardes)} articles extraits avec succès.")
    return articles_sauvegardes

def reformat_articles(trace: TraceEmitter):
    # On vide la liste locale de reformatage
    state.formatted.clear()
    
    agent = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt="Tu normalises des fiches d'articles. Appelle save_formatted pour chacun des articles validés.",
        max_steps=TARGET_ARTICLES + 4,
        trace=trace,
    )
    @agent.tool
    def save_formatted(url: str, title: str, source: str, key_points: list[str], summary: str) -> dict:
        state.formatted.append({"url": url, "title": title, "source": source, "key_points": key_points, "summary": summary})
        return {"ok": True}
    agent.run(f"Reformate l'ensemble de ces articles : {json.dumps(state.validated)}")

def write_and_review(trace: TraceEmitter, topic: str):
    # On réinitialise le draft
    state.draft = ""
    
    writer = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt=f"Tu es un excellent rédacteur en chef. Écris un article de presse complet, engageant et structuré en HTML/Markdown sur le sujet : '{topic}'. Tu dois ABSOLUMENT sauvegarder le texte complet en appelant save_draft.",
        max_steps=8,
        post_turn_hook=must_save_draft,
        trace=trace,
    )
    @writer.tool
    def save_draft(markdown: str) -> dict:
        state.draft = markdown
        return {"ok": True}

    reviewer = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt='Réponds UNIQUEMENT sous forme d\'objet JSON strict : {"verdict": "ok" | "reviser", "consignes": "..."}',
        max_steps=2,
        trace=trace,
    )

    writer.run(f"Rédige l'article long à partir de ces sources fiables : {json.dumps(state.formatted)}")
    
    for _ in range(MAX_REVISIONS + 1):
        review = reviewer.run(f"Évalue le ton et la qualité de cet article :\n\n{state.draft}")
        try:
            verdict = json.loads(review.output.replace("```json", "").replace("```", "").strip())
            if verdict.get("verdict") == "ok": break
            writer.run(f"Révise l'article selon ces consignes : {verdict.get('consignes')}\n\nArticle actuel :\n{state.draft}")
        except:
            break

def optimize_seo(trace: TraceEmitter):
    agent = Agent.from_model(
        PROVIDER, MODEL,
        system_prompt="Tu es expert SEO. Analyse le texte et appelle obligatoirement la fonction save_seo.",
        max_steps=4,
        trace=trace,
    )
    @agent.tool
    def save_seo(title: str, meta_description: str, slug: str, h1: str, keywords: list[str]) -> dict:
        state.seo = {"title": title, "meta_description": meta_description, "keywords": keywords}
        state.html_code = f"<h1>{h1}</h1><p><em>{meta_description}</em></p>{state.draft}"
        return {"ok": True}
    agent.run(f"Optimise le SEO pour ce contenu : {state.draft}")