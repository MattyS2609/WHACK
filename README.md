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

Build the real dataset, model and research report, in this order:

    python -m data.data_pipeline --download   # data/cleaned_players.csv and data/processed/*
    python -m valuation.prepare_data          # valuation_players.csv (serving) and valuation_training_enriched.csv
    python -m valuation.train_model --data data/processed/valuation_training_enriched.csv
                                              # valuation/saved_model.joblib, chosen on validation MAE.
                                              # Without --data it trains on the plain table, which has
                                              # no previous valuations.
    python -m research.run                    # research/reports/latest.json and latest.md (H1-H5)
    python -m recruitment.backtest            # adds R1 (forecasts) and R2 (recommendations) to the report

Then check every demo route on the real data, without starting a server:

    python -m data.smoke_demo --skip-research-run

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| FRONTEND_ORIGINS | http://localhost:3000 | Comma-separated FastAPI CORS origins |
| VALUATION_MODEL_PATH | valuation/saved_model.joblib | Model artifact path |
| RECRUITMENT_PLAYERS_CSV | data/cleaned_players.csv | Player data override |
| RECRUITMENT_CLUBS_CSV | data/processed/clubs.csv | Club data override |
| NEXT_PUBLIC_API_URL | http://localhost:8000 | FastAPI URL used by the frontend |
| OLLAMA_API_URL | http://localhost:11434 | Local Ollama API base URL |
| OLLAMA_MODEL | llama3.2:3b | Ollama model used by assistant endpoints |
| OLLAMA_TIMEOUT_SECONDS | 120 | Maximum wait for an Ollama response |

The frontend always uses the FastAPI backend. The header badge shows whether the
assistant is using Ollama or its offline templates.

## Frontend

The Next.js frontend lives in [`frontend/`](./frontend) and uses the typed adapter in [`frontend/lib/api.ts`](./frontend/lib/api.ts) to call the FastAPI backend.

```bash
cd frontend
npm install
npm run dev     # the app
npm test        # unit tests for the frontend's pure logic (lib/*.test.mjs)
npm run lint && npm run build
```

Open `http://localhost:3000`.

Configure `frontend/.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Main user flow

1. **AI research:** see every hypothesis (H1–H5, R1, R2 and the assistant's) with its real, lucky, rejected or inconclusive verdict. Expand one for per-season evidence, error breakdowns, feature importance and limitations. Also read the best model's systematic errors, and the consistency checks that confirm every hypothesis is comparable.
2. **Player valuation:** search for a player (accents optional) to see their predicted value and the model behind it, their season-by-season trajectory, a 1–3 season forecast with confidence, and destinations for the next three windows.
3. **Club recruitment:** choose a club from the project's leagues (Premier League, La Liga, Serie A, Bundesliga, Ligue 1, Eredivisie) to see squad needs. Pick a position to get a ranked shortlist, drawn only from those leagues, with market value and forecast growth.
4. **Custom analysis:** enter a player who isn't in the data to get a value estimate, forecast and destinations. Add a previous market value if known; without one, a labelled statistics-only model is used.
5. **Assistant:** ask it to test new hypotheses. It proposes three distinct, untested hypotheses (Ollama, or an offline pool of research questions): two that ask whether a feature adds to the previous valuation, and one that asks whether statistics alone beat a basic median heuristic. It tests them together, then tries to combine the best "real" hypotheses into a stronger one. It summarises every result. A batch takes a few seconds.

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

Ollama is optional. When it isn't running, or the model isn't installed, the
assistant answers from templates that restate only the supplied numbers
(`"source": "template"` in the response), so the demo still works. No paid API key
is required.

Assistant prompts use only backend-supplied measurements and keep measured statistics separate from generated opinion.

## Data and model pipeline

Canonical attribute names and cleaning rules are documented in [data/SCHEMA.md](data/SCHEMA.md).
From the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.prepare_data
python -m valuation.train_model --data data/processed/valuation_training_enriched.csv
python -m research.run
python -m pytest -q
uvicorn backend.main:app --reload
```

The data build writes `data/cleaned_players.csv` for recruitment and
`data/processed/valuation_training.csv` for training. Read
`data/processed/pipeline_report.json` for the filters and data-quality counts, and
`valuation/saved_model.evaluation.json` for model evaluation. Training compares the
previous-valuation baseline, Random Forest and XGBoost variants and keeps the best on
validation MAE (currently the previous-valuation baseline). Players are valued from
their latest row in `data/processed/valuation_players.csv`.

All routes are listed below. Assistant text uses only supplied measurements and keeps
opinions separate. See [validation status](docs/pipeline-validation.md) for tested paths and limitations.

## API routes

Player and custom analysis: GET /players?search=, GET /players/{player_id},
GET /players/{player_id}/forecast, GET
/players/{player_id}/destinations?window=0|1|2, and POST
/custom-player/analyse.

Recruitment: GET /positions, GET /clubs, GET /clubs/{club}/needs, and POST
/recommendations.

Research: GET /research/hypotheses, GET /research/allowed, GET
/research/experiments, GET /research/report, POST /research/run, POST
/research/run-batch and POST /research/combine.

Status: GET /status reports whether the assistant can reach Ollama.

Assistant: POST /assistant/hypotheses, POST /assistant/summary, and POST
/assistant/scouting-report.

## Run the application

Optionally install and start Ollama, then download the local model:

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
