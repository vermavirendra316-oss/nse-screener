"""Result (earnings) dates for the E mark on the charts, from Yahoo Finance. Never stops the build."""
import json
import time
from datetime import date

import scanner

FILE = scanner.DATA_DIR / "earnings.json"


def _cache():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}


def load():
    """{symbol: ["2026-10-15", ...]}"""
    return {s: v["e"] for s, v in _cache().items() if v.get("e")}


def fetch(symbol):
    import yfinance as yf

    df = yf.Ticker(symbol + ".NS").get_earnings_dates(limit=12)
    return [] if df is None else sorted({d.strftime("%Y-%m-%d") for d in df.index})


def update(symbols, log=print, budget=600, max_age=7, fetcher=fetch, pause=0.2):
    """Refresh stocks not checked for `max_age` days, never-checked first, for at most `budget` seconds.
    What is left over is picked up on the next daily run."""
    scanner.DATA_DIR.mkdir(exist_ok=True)
    cache, today, start = _cache(), date.today(), time.monotonic()
    due = [s for s in symbols if s not in cache or (today - date.fromisoformat(cache[s]["t"])).days >= max_age]
    due.sort(key=lambda s: cache.get(s, {}).get("t", ""))  # stable: keeps the given order among equals
    done = failed = 0
    for s in due:
        if time.monotonic() - start > budget or failed >= 40:  # 40 in a row: Yahoo is refusing us
            break
        dates = cache.get(s, {}).get("e", [])
        try:
            dates = fetcher(s) or dates
            done, failed = done + 1, 0
        except Exception:
            failed += 1
        cache[s] = {"t": today.isoformat(), "e": dates}
        time.sleep(pause)
    FILE.write_text(json.dumps(cache, separators=(",", ":")))
    log(f"Result dates: {done} checked, {len(load())} stocks have dates")
