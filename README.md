# WHACK

Football scouting and recruitment intelligence platform.

## Setup

From the repository root:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt

On macOS, install the OpenMP runtime required by XGBoost:

    brew install libomp
    export DYLD_LIBRARY_PATH="/opt/homebrew/opt/libomp/lib:$DYLD_LIBRARY_PATH"

Build the real dataset, model, and research report:

    python -m data.data_pipeline --download
    python -m valuation.train_model
    python -m research.run

The data pipeline writes data/cleaned_players.csv and the processed tables.
Research writes research/reports/latest.json and latest.md.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| FRONTEND_ORIGINS | http://localhost:3000 | Comma-separated FastAPI CORS origins |
| VALUATION_MODEL_PATH | valuation/saved_model.joblib | Model artifact path |
| RECRUITMENT_PLAYERS_CSV | data/cleaned_players.csv | Player data override |
| RECRUITMENT_CLUBS_CSV | data/processed/clubs.csv | Club data override |
| RECRUITMENT_VALUATION_HISTORY_CSV | pipeline default | Valuation-history override |
| NEXT_PUBLIC_MOCK_MODE | true | Frontend mock switch; use false for real data |
| NEXT_PUBLIC_API_URL | http://localhost:8000 | FastAPI URL used by the frontend |
| ASSISTANT_MOCK_MODE | true | Local assistant text when true |
| OPENAI_API_KEY | unset | Required only when assistant mock mode is false |
| OPENAI_MODEL | gpt-4o-mini | OpenAI-compatible model name |
| OPENAI_API_URL | OpenAI chat-completions URL | OpenAI-compatible endpoint |

Never commit OPENAI_API_KEY or any .env file.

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

### Demo flow

1. Open **Player valuation** and search a player to inspect measured stats, value history, error band and 1–3 season forecast.
2. Use **Club recruitment** to rank targets by position, budget and age.
3. Use **Custom analysis** to test a hypothetical player profile.
4. Open **AI research** to compare models and see real/lucky/inconclusive verdicts.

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

The report prompt must pass only backend-supplied player fields and should keep measured statistics separate from generated opinion. The current mock report follows the same constraint: it interpolates supplied statistics and labels conclusions as fit, strengths, weaknesses, value, and risk rather than inventing new metrics.

## Data and model pipeline

Canonical attribute names and cleaning rules are documented in [data/SCHEMA.md](data/SCHEMA.md).
From the repository root:

```sh
python3 -m venv valuation/.venv
source valuation/.venv/bin/activate
python -m pip install -r requirements.txt
python -m data.data_pipeline --download
python -m valuation.train_model
python -m research.run
DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib python -m pytest -q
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
are labelled separately; provide any production LLM key through an environment
variable and never commit it.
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

## Real-data smoke demo

Start the API with uvicorn backend.main:app --reload and the frontend with
NEXT_PUBLIC_MOCK_MODE=false npm run dev from frontend/. Then open
http://localhost:3000 and search a player, inspect their valuation history and
forecast, choose a real club, run a shortlist, inspect research verdicts, and
try custom analysis.

The backend routes can also be exercised without a separate server:

    DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib python -m scripts.smoke_demo

Use --skip-research-run for a faster read-only check. The default smoke command
also exercises POST /research/run and may update the research report.
