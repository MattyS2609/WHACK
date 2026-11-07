# WHACK

Football scouting and recruitment intelligence platform.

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
python -m pytest data/tests valuation/tests recruitment/tests backend/tests -q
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
