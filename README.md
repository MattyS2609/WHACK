# WHACK

Football scouting and recruitment intelligence platform.

## Backend setup

From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux, use the equivalent virtual-environment activation command. If
XGBoost cannot load on macOS, install its OpenMP runtime:

```bash
brew install libomp
export DYLD_LIBRARY_PATH="/opt/homebrew/opt/libomp/lib:$DYLD_LIBRARY_PATH"
```

Build the real dataset, model, and research report:

    python -m data.data_pipeline --download
    python -m valuation.train_model
    python -m research.run

The data pipeline writes data/cleaned_players.csv and the processed tables.
Research writes research/reports/latest.json and latest.md.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| FRONTEND_ORIGINS | http://localhost:3000 | Comma-separated FastAPI CORS origins |
| VALUATION_MODEL_PATH | valuation/saved_model.joblib | Model artifact path |
| RECRUITMENT_PLAYERS_CSV | data/cleaned_players.csv | Player data override |
| RECRUITMENT_CLUBS_CSV | data/processed/clubs.csv | Club data override |
| RECRUITMENT_VALUATION_HISTORY_CSV | pipeline default | Valuation-history override |
| NEXT_PUBLIC_API_URL | http://localhost:8000 | FastAPI URL used by the frontend |
| OLLAMA_API_URL | http://localhost:11434 | Local Ollama API base URL |
| OLLAMA_MODEL | llama3.2:3b | Ollama model used by assistant endpoints |
| OLLAMA_TIMEOUT_SECONDS | 120 | Maximum wait for an Ollama response |

The frontend always uses the FastAPI backend. The status badge reports **Live
data** only when Ollama is running and the configured model is installed.

## Frontend

The Next.js frontend lives in [`frontend/`](./frontend) and uses the typed adapter in [`frontend/lib/api.ts`](./frontend/lib/api.ts) to call the FastAPI backend.

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

Configure `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Main user flow

1. Open **Player valuation** and search a player to inspect measured stats, value history, error band and 1–3 season forecast.
2. Use **Club recruitment** to rank targets by position, budget and age.
3. Use **Custom analysis** to test a hypothetical player profile.
4. Open **AI research** to compare models and see real/lucky/inconclusive verdicts.
5. Ask the local Ollama assistant to propose and test a hypothesis using XGBoost by default, with occasional Random Forest runs for diversity.

### Backend integration

The frontend integration contract is represented by `RecruitmentRequest`, `Player`, `fetchRecommendations`, `getPlayer`, `analyseCustomPlayer`, and `fetchResearch` in `frontend/lib/api.ts`. These functions always call the FastAPI backend.

Assistant reports use Ollama, a free local model runner. Install Ollama from
https://ollama.com, then download the default model:

```bash
ollama pull llama3.2:3b
```

The backend uses these optional settings:

```env
OLLAMA_API_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=120
```

The status badge shows live data only when Ollama is running and that model is installed. Otherwise it shows demo data and assistant requests return an explicit service-unavailable error; no paid API key is required.

Assistant prompts use only backend-supplied measurements and keep measured statistics separate from generated opinion.

## Data and model pipeline

Canonical attribute names and cleaning rules are documented in [data/SCHEMA.md](data/SCHEMA.md).
From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.train_model
python -m research.run
python -m pytest -q
uvicorn backend.main:app --reload
```

The data build writes `data/cleaned_players.csv` for recruitment and
`data/processed/valuation_training.csv` for training. Read
`data/processed/pipeline_report.json` for the filters and data-quality counts, and
`valuation/saved_model.evaluation.json` for model evaluation. The model uses four
historical numeric features; current profile categories are excluded.

The backend exposes `/players`, `/players/{player_id}`, `/custom-player/analyse`,
`/assistant/*`, `/positions`, `/clubs`, `/clubs/{club}/needs` and
`/recommendations`. Assistant text uses only supplied measurements and opinions
See [validation status](docs/pipeline-validation.md) for tested paths and limitations.

## API routes

Player and custom analysis: GET /players?search=, GET /players/{player_id},
GET /players/{player_id}/forecast, GET
/players/{player_id}/destinations?window=0|1|2|3, and POST
/custom-player/analyse.

Recruitment: GET /positions, GET /clubs, GET /clubs/{club}/needs, and POST
/recommendations.

Research: GET /research/hypotheses, GET /research/experiments, GET
/research/report, and POST /research/run.

Assistant: POST /assistant/hypotheses, POST /assistant/summary, and POST
/assistant/scouting-report.

## Run the application

Install and start Ollama, then download the local model:

```powershell
ollama pull llama3.2:3b
```

Start the backend from the repository root:

```powershell
uvicorn backend.main:app --reload
```

In a second terminal, start the frontend:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). Search a player, inspect
their forecast, run a recruitment shortlist, test custom analysis, and try the
AI research assistant. Ollama runs locally; no paid API key or sign-in is
required.
