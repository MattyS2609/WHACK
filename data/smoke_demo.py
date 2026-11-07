"""Exercise the real-data demo routes through the FastAPI application.

Run from the repository root:

    DYLD_LIBRARY_PATH=/opt/homebrew/opt/libomp/lib python -m scripts.smoke_demo

The script uses TestClient, so no separate API server is required. It reports
every route's status and elapsed time and exits non-zero if a route fails.
"""

from __future__ import annotations

import argparse
import sys
import time

from fastapi.testclient import TestClient

from backend.main import app
from recruitment.data import load_players


def _sample_inputs() -> tuple[str, str, str, int]:
    players = load_players()
    row = players.sort_values(["season_start_year", "player_id"]).iloc[-1]
    player_id = str(int(row["player_id"]))
    name = str(row["name"])
    club = str(row["current_club_name"])
    position = str(row.get("sub_position", ""))
    return player_id, name, club, position


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-research-run",
        action="store_true",
        help="skip POST /research/run, which can take longer and writes a report",
    )
    args = parser.parse_args()

    player_id, player_name, club, position = _sample_inputs()
    failures = 0
    client = TestClient(app)

    def call(label: str, method: str, path: str, **kwargs: object) -> None:
        nonlocal failures
        started = time.perf_counter()
        try:
            response = client.request(method, path, **kwargs)
            elapsed = time.perf_counter() - started
            ok = 200 <= response.status_code < 300
            status = "PASS" if ok else "FAIL"
            print(f"{status:4} {elapsed:7.2f}s {method:4} {path} [{response.status_code}]")
            if not ok:
                print(f"     {response.text[:240]}")
                failures += 1
        except Exception as error:  # pragma: no cover - smoke diagnostics
            elapsed = time.perf_counter() - started
            print(f"FAIL {elapsed:7.2f}s {method:4} {path} [error]")
            print(f"     {type(error).__name__}: {error}")
            failures += 1

    print(f"Real-data smoke demo: player={player_id} ({player_name}), club={club!r}")
    call("positions", "GET", "/positions")
    call("players", "GET", "/players", params={"search": player_name})
    call("player profile", "GET", f"/players/{player_id}")
    call("forecast", "GET", f"/players/{player_id}/forecast")
    call("destinations", "GET", f"/players/{player_id}/destinations", params={"window": 0})
    call("clubs", "GET", "/clubs")
    call("club needs", "GET", f"/clubs/{club}/needs")
    call(
        "recommendations",
        "POST",
        "/recommendations",
        json={
            "club": club,
            "position": position,
            "budget": 100_000_000,
            "max_age": 30,
        },
    )
    call(
        "custom player",
        "POST",
        "/custom-player/analyse",
        json={
            "name": "Smoke-test player",
            "age": 21,
            "position": position,
            "minutes_played": 1800,
            "goals": 5,
            "assists": 4,
        },
    )
    call("research hypotheses", "GET", "/research/hypotheses")
    call("research experiments", "GET", "/research/experiments")
    call("research report", "GET", "/research/report")
    call("assistant hypotheses", "POST", "/assistant/hypotheses", json={"data": {}})
    call(
        "assistant summary",
        "POST",
        "/assistant/summary",
        json={"data": {"player_id": player_id, "name": player_name}},
    )
    call(
        "assistant scouting report",
        "POST",
        "/assistant/scouting-report",
        json={"data": {"player_id": player_id, "club": club}},
    )

    if args.skip_research_run:
        print("SKIP            POST /research/run (--skip-research-run)")
    else:
        hypotheses = client.get("/research/hypotheses")
        hypothesis = hypotheses.json()[0] if hypotheses.status_code == 200 else {}
        call("research run", "POST", "/research/run", json=hypothesis)

    print(f"Smoke demo {'PASS' if failures == 0 else 'FAIL'}: {failures} failed route(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
