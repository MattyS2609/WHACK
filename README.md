# WHACK

## Data pipeline

Developer 1's reproducible pipeline creates the shared player-season dataset.

    python3 -m pip install -r requirements.txt
    python3 data_pipeline.py --download

The command downloads all 12 upstream tables into data/raw/, writes filtered
intermediate tables into data/processed/, and writes data/cleaned_players.csv.
To use existing raw files, omit --download. The output schema and limitations
are documented in data/SCHEMA.md.

The cleaned dataset includes only L1, ES1, GB1, FR1, NL1, PO1, CL, EL, USC,
FIWC, and EURO. FIWC/EURO appearances are restricted to quarter-finals,
semi-finals, and finals. Players must have at least 20 appearances across all
included competitions. The dataset uses player_id as its identifier, keeps
season history, exposes goals and assists per 90, and leaves unsupported
advanced metrics null.
