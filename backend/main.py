"""WHACK API. Run from the repository root:

    uvicorn backend.main:app --reload

Interactive docs at http://localhost:8000/docs. Each workstream adds its routes
in backend/routes/ and includes them below with one line.
"""

import os

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes import assistant, players, recruitment, research

app = FastAPI(title="WHACK scouting API")

# Comma-separated origins allowed to call the API; defaults to the Next.js dev server.
FRONTEND_ORIGINS = os.environ.get("FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in FRONTEND_ORIGINS],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/status")
def status() -> dict[str, bool | str]:
    """Report whether the configured local Ollama model is reachable."""
    base_url = os.environ.get("OLLAMA_API_URL", "http://localhost:11434").rstrip("/")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2:3b")
    try:
        response = httpx.get(f"{base_url}/api/tags", timeout=2)
        response.raise_for_status()
        models = response.json().get("models", [])
        live = any(item.get("name") == model for item in models)
    except (httpx.HTTPError, TypeError, ValueError):
        live = False
    return {"mode": "live" if live else "demo", "llm_configured": live, "provider": "ollama", "model": model}


app.include_router(recruitment.router)  # Developer 3: /positions, /clubs, /clubs/{club}/needs, /recommendations
app.include_router(players.router)
app.include_router(assistant.router)
app.include_router(research.router)  # Developer 2: /research/hypotheses, /experiments, /report, /run
