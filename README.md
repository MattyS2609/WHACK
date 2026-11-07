# WHACK

Football scouting and recruitment intelligence platform.

## Frontend

The Next.js demo lives in [`frontend/`](./frontend). It currently uses typed mock responses from [`frontend/lib/api.ts`](./frontend/lib/api.ts), so the end-to-end recruitment journey works before the FastAPI modules are connected.

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

### Demo flow

1. Pick a club from the workspace header.
2. Open **Recruitment brief** and set a position, budget, age ceiling, and preferred attributes.
3. Review ranked recommendations on **Overview**.
4. Open a player for measured statistics, strengths, watch-outs, and a data-grounded scouting report.
5. Add players to **Compare** for a side-by-side decision view.

### Backend integration

The frontend integration contract is represented by `RecruitmentRequest`, `Player`, `PlayerStats`, `fetchRecommendations`, and `generateScoutingReport` in `frontend/lib/api.ts`. Replace the mock implementations with calls to the FastAPI backend while preserving these shapes.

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

The backend exposes `/positions`, `/clubs`, `/clubs/{club}/needs` and
`/recommendations`. The frontend above remains a mock demonstration and still needs
an adapter for the backend's request/response fields and position labels.
See [validation status](docs/pipeline-validation.md) for tested paths and limitations.
