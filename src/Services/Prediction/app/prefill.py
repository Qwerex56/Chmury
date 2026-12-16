"""
Opcjonalne zasilenie cache map (np. przed pokazem albo po wyczyszczeniu wolumenu). Normalnie niepotrzebne:
mapa liczy się sama przy pierwszym zapytaniu o dany dzień. Pogodę pobiera cierpliwie (czeka po limicie).

    docker compose run --rm prediction-api python -m app.prefill                 # bieżący/ostatni sezon
    docker compose run --rm prediction-api python -m app.prefill --from 2026-06-01 --to 2026-06-30
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import date, timedelta

from .main import predictions, season_range, weather_store
from .weather import PAST_DAYS


async def prefill(start: date, end: date) -> None:
    await weather_store.ensure(start - timedelta(days=PAST_DAYS - 1), end, patient=True)
    day = start
    while day <= end:
        await predictions.get(day, date.today())
        day += timedelta(days=1)
    print(f"Cache map: {start}..{end} gotowy ({predictions.stats})")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    default_from, default_to = season_range(date.today())
    parser = argparse.ArgumentParser(description="Zasilenie cache map predykcji")
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=default_from)
    parser.add_argument("--to", dest="end", type=date.fromisoformat, default=default_to)
    args = parser.parse_args()
    asyncio.run(prefill(args.start, args.end))


if __name__ == "__main__":
    main()
