"""
NSE momentum scanner (Qullamaggie-style) built on free end-of-day data.

Filters (same as the screenshot):
  Price > 20 | Avg volume (30D) > 100K | ADR > 3% | Market cap > 10B INR
  Price > SMA10 > SMA20 > SMA50 > SMA150 > SMA200

CLI usage:
  python scanner.py update          # download / refresh daily data
  python scanner.py update --full   # force a full re-download
  python scanner.py scan            # run the scan, print + save results

Data source: yfinance (free, unofficial). Symbols come from NSE's public
equity list. Prices are split-adjusted (not dividend-adjusted).
"""
from __future__ import annotations

import argparse
import io
import json
import logging
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
PRICES_FILE = DATA_DIR / "prices.csv.gz"
SYMBOLS_FILE = DATA_DIR / "symbols.csv"
MCAP_FILE = DATA_DIR / "mcap.json"

NSE_LIST_URLS = [
    "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
    "https://archives.nseindia.com/content/equities/EQUITY_L.csv",
]
HISTORY_DAYS = 1100     # ~3 years: 500 chart days + 200 for SMA200
BATCH_SIZE = 100        # tickers per yfinance request
SMA_LENGTHS = (10, 20, 50, 150, 200)

DEFAULT_FILTERS = dict(
    min_price=20.0,
    min_avg_vol=100_000,
    min_adr=3.0,
    min_mcap=10e9,       # 10 billion INR = 1,000 crore
    ma_stack=True,
)


# --------------------------------------------------------------------------
# Symbols
# --------------------------------------------------------------------------
IPO_DAYS = 365  # a "new listing" is one listed within this many days


def _ipo_cutoff() -> str:
    return (pd.Timestamp.today() - pd.Timedelta(days=IPO_DAYS)).strftime("%Y-%m-%d")


def recent_ipos() -> list[str]:
    """Symbols listed in the last IPO_DAYS days, newest first."""
    if not SYMBOLS_FILE.exists():
        return []
    df = pd.read_csv(SYMBOLS_FILE)
    if "LISTED" not in df.columns:
        return []
    df = df[df["LISTED"].fillna("").astype(str) >= _ipo_cutoff()]
    return df.sort_values(["LISTED", "SYMBOL"], ascending=[False, True])["SYMBOL"].astype(str).tolist()


def get_symbols(refresh: bool = False) -> list[str]:
    """NSE equity symbols (series EQ). Cached in data/symbols.csv.

    If the NSE download is blocked, create data/symbols.csv yourself with one
    column named SYMBOL (e.g. RELIANCE, TCS, ...).
    """
    DATA_DIR.mkdir(exist_ok=True)
    if SYMBOLS_FILE.exists() and not refresh:
        return pd.read_csv(SYMBOLS_FILE)["SYMBOL"].astype(str).tolist()

    import requests

    r, err = None, None
    for url in NSE_LIST_URLS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            break
        except Exception as e:
            r, err = None, e
    if r is None:
        if SYMBOLS_FILE.exists():   # keep yesterday's list
            return pd.read_csv(SYMBOLS_FILE)["SYMBOL"].astype(str).tolist()
        fb = Path(__file__).parent / "symbols_fallback.csv"   # optional backup list
        if fb.exists():
            df = pd.read_csv(fb)
            df[["SYMBOL"]].to_csv(SYMBOLS_FILE, index=False)
            return df["SYMBOL"].astype(str).tolist()
        raise RuntimeError(
            f"Could not download the NSE symbol list ({err}). Create {SYMBOLS_FILE} "
            "manually with a single column named SYMBOL."
        )

    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip() for c in df.columns]
    series = df["SERIES"].str.strip()
    listed = pd.to_datetime(df["DATE OF LISTING"].str.strip(), format="%d-%b-%Y", errors="coerce")
    df["LISTED"] = listed.dt.strftime("%Y-%m-%d")
    df = df[series == "EQ"]  # BE (trade-to-trade) is left out
    df[["SYMBOL", "LISTED"]].to_csv(SYMBOLS_FILE, index=False)
    return df["SYMBOL"].tolist()


# --------------------------------------------------------------------------
# Price data
# --------------------------------------------------------------------------
def _download(tickers: list[str], start: str, log=print) -> pd.DataFrame:
    """Download daily OHLCV for tickers (e.g. 'RELIANCE.NS') into one long frame."""
    import yfinance as yf

    cols = ["Open", "High", "Low", "Close", "Volume"]
    frames = []
    for i in range(0, len(tickers), BATCH_SIZE):
        batch = tickers[i : i + BATCH_SIZE]
        log(f"Downloading {i + 1}-{i + len(batch)} of {len(tickers)} ...")
        try:
            raw = yf.download(
                batch, start=start, interval="1d", auto_adjust=False,
                group_by="ticker", threads=True, progress=False,
            )
        except Exception as e:
            log(f"  batch failed: {e}")
            continue
        for t in batch:
            if isinstance(raw.columns, pd.MultiIndex):
                if t not in raw.columns.get_level_values(0):
                    continue
                df = raw[t]
            else:
                df = raw
            if not set(cols).issubset(df.columns):
                continue
            df = df[cols].dropna(subset=["Close"]).copy()
            if df.empty:
                continue
            idx = pd.DatetimeIndex(df.index)
            if idx.tz is not None:
                idx = idx.tz_localize(None)
            df.index = idx.normalize()
            df.index.name = "Date"
            df["Ticker"] = t
            frames.append(df.reset_index())
    if not frames:
        # Typed Date column: a plain empty frame would turn merged dates into text.
        return pd.DataFrame(columns=["Date", *cols, "Ticker"]).astype({"Date": "datetime64[ns]"})
    return pd.concat(frames, ignore_index=True)


def update_prices(full: bool = False, log=print) -> None:
    """Fetch history once, then only the latest few days on later runs."""
    DATA_DIR.mkdir(exist_ok=True)
    tickers = [s + ".NS" for s in get_symbols(refresh=True)]
    full_start = (pd.Timestamp.today() - pd.Timedelta(days=HISTORY_DAYS)).strftime("%Y-%m-%d")

    need_full = full or not PRICES_FILE.exists()
    if not need_full:
        old = load_prices()
        if old["Date"].min() > pd.Timestamp(full_start) + pd.Timedelta(days=45):
            log("Saved history is too short, doing a one-time full download ...")
            need_full = True
    if need_full:
        log("Full download (this takes a few minutes the first time) ...")
        out = _download(tickers, full_start, log)
    else:
        start = (old["Date"].max() - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
        recent = _download(tickers, start, log)

        # A newly listed symbol has no saved history yet: fetch all of it.
        have = set(old["Ticker"])
        new = [t for t in tickers if t not in have]
        if new:
            recent = pd.concat([recent[~recent["Ticker"].isin(new)],
                                _download(new, full_start, log)], ignore_index=True)

        # A split/bonus changes old prices. If the overlapping days no longer
        # match what we stored, re-download that ticker's full history.
        both = old.merge(recent, on=["Ticker", "Date"], suffixes=("_old", "_new"))
        drift = (both["Close_new"] / both["Close_old"] - 1).abs()
        bad = both.loc[drift > 0.01, "Ticker"].unique().tolist()
        if bad:
            log(f"{len(bad)} ticker(s) look split/bonus-adjusted; refreshing their history ...")
            old = old[~old["Ticker"].isin(bad)]
            recent = recent[~recent["Ticker"].isin(bad)]
            recent = pd.concat([recent, _download(bad, full_start, log)], ignore_index=True)

        out = pd.concat([old, recent], ignore_index=True)
        out = out.drop_duplicates(["Ticker", "Date"], keep="last")

    n = out["Ticker"].nunique() if len(out) else 0
    if n < 0.5 * len(tickers):
        raise RuntimeError(f"Only {n} of {len(tickers)} tickers downloaded (Yahoo may be "
                           "rate-limiting). Nothing was saved; try again later.")
    cutoff = pd.Timestamp.today().normalize() - pd.Timedelta(days=HISTORY_DAYS)
    out = out[out["Date"] >= cutoff].sort_values(["Ticker", "Date"])
    out.to_csv(PRICES_FILE, index=False)
    log(f"Saved {out['Ticker'].nunique()} tickers, last date {out['Date'].max().date()}.")


def load_prices() -> pd.DataFrame:
    return pd.read_csv(PRICES_FILE, parse_dates=["Date"])


# --------------------------------------------------------------------------
# Indicators + scan
# --------------------------------------------------------------------------
def _metrics(g: pd.DataFrame) -> dict | None:
    """Latest-day indicators for one ticker (g sorted by Date)."""
    if len(g) < 200:
        return None
    c, h, l, v = g["Close"], g["High"], g["Low"], g["Volume"]
    last = c.iloc[-1]
    row = {
        "Close": last,
        "Chg%": 100 * (last / c.iloc[-2] - 1),
        "AvgVol30": v.tail(30).mean(),
        # ADR% = 100 * (mean of daily High/Low over 20 days - 1)
        "ADR%": 100 * ((h.tail(20) / l.tail(20).replace(0, np.nan)).mean() - 1),
        "Perf3M%": 100 * (last / c.iloc[-64] - 1),
        "Perf6M%": 100 * (last / c.iloc[-127] - 1),
        "Perf9M%": 100 * (last / c.iloc[-190] - 1),
        "Perf12M%": 100 * (last / c.iloc[-253] - 1) if len(c) >= 253 else np.nan,
        "Perf1M%": 100 * (last / c.iloc[-22] - 1),
        "FromHigh%": 100 * (last / h.tail(252).max() - 1),   # 0 = at the 52-week high
        "VolRatio": v.iloc[-1] / v.tail(30).mean() if v.tail(30).mean() else np.nan,  # today vs 30D avg
    }
    for n in SMA_LENGTHS:
        row[f"SMA{n}"] = c.tail(n).mean()
    return row


def _rs_rating(df: pd.DataFrame) -> pd.Series:
    """IBD-style RS rating (1-99): weighted 3/6/9/12-month performance, ranked against every stock."""
    parts = {"Perf3M%": 0.4, "Perf6M%": 0.2, "Perf9M%": 0.2, "Perf12M%": 0.2}
    num = sum(df[c].fillna(0) * w for c, w in parts.items())
    den = sum(df[c].notna() * w for c, w in parts.items())
    score = (num / den).where(den > 0)
    return (score.rank(pct=True) * 98 + 1).round(0)


def compute_all(prices: pd.DataFrame) -> pd.DataFrame:
    """Indicators for every ticker. Do this once; filter as often as you like."""
    latest = prices["Date"].max()
    rows = []
    for ticker, g in prices.groupby("Ticker", sort=False):
        g = g.sort_values("Date")
        if g["Date"].iloc[-1] < latest - pd.Timedelta(days=5):
            continue  # suspended / delisted
        m = _metrics(g)
        if m:
            m["Ticker"] = ticker
            rows.append(m)
    df = pd.DataFrame(rows)
    if not df.empty:
        df.insert(0, "Symbol", df.pop("Ticker").str.replace(".NS", "", regex=False))
        df["RS"] = _rs_rating(df)
    return df


def apply_filters(m: pd.DataFrame, min_price, min_avg_vol, min_adr, ma_stack=True, **_) -> pd.DataFrame:
    """Everything except market cap (that needs a separate, slower lookup)."""
    mask = (m["Close"] > min_price) & (m["AvgVol30"] > min_avg_vol) & (m["ADR%"] > min_adr)
    if ma_stack:
        mask &= (
            (m["Close"] > m["SMA10"]) & (m["SMA10"] > m["SMA20"]) & (m["SMA20"] > m["SMA50"])
            & (m["SMA50"] > m["SMA150"]) & (m["SMA150"] > m["SMA200"])
        )
    return m[mask].copy()


def get_market_caps(symbols: list[str], max_age_days: int = 7, log=print) -> dict:
    """Market cap via yfinance, only for the (few) stocks that passed the scan.
    A failed request keeps the last good value and is tried again on the next run."""
    import yfinance as yf

    DATA_DIR.mkdir(exist_ok=True)
    cache = json.loads(MCAP_FILE.read_text()) if MCAP_FILE.exists() else {}
    today = date.today()
    failed = kept = 0
    noise = logging.getLogger("yfinance")  # prints one HTTP error per refused request
    level = noise.level
    noise.setLevel(logging.CRITICAL)
    try:
        for s in symbols:
            hit = cache.get(s)
            if hit and hit["mc"] and (today - date.fromisoformat(hit["d"])).days <= max_age_days:
                continue
            try:
                mc = float(yf.Ticker(s + ".NS").fast_info["market_cap"])
                if not 0 < mc < float("inf"):
                    mc = None
            except Exception:
                mc = None
            if mc:
                cache[s] = {"mc": mc, "d": today.isoformat()}
                continue
            failed += 1
            if hit and hit["mc"]:
                kept += 1  # old date stays, so it is asked again next time
            else:
                cache[s] = {"mc": None, "d": today.isoformat()}
    finally:
        noise.setLevel(level)
    MCAP_FILE.write_text(json.dumps(cache))
    if failed:
        log(f"Market cap: {failed} stocks not received from Yahoo, {kept} kept their earlier value, "
            f"{failed - kept} have none")
    return {s: cache[s]["mc"] for s in symbols}


def run_scan(metrics: pd.DataFrame, **filters) -> pd.DataFrame:
    """Full scan = technical filters, then market-cap filter on the survivors."""
    f = {**DEFAULT_FILTERS, **filters}
    hits = apply_filters(metrics, **f)
    if hits.empty:
        return hits
    caps = get_market_caps(hits["Symbol"].tolist())
    hits["MktCap(B)"] = hits["Symbol"].map(caps).astype(float) / 1e9
    # Keep stocks whose cap couldn't be fetched (NaN) rather than silently dropping them
    keep = hits["MktCap(B)"].isna() | (hits["MktCap(B)"] * 1e9 >= f["min_mcap"])
    return hits[keep].sort_values("Perf3M%", ascending=False).reset_index(drop=True)


def tradingview_list(symbols) -> str:
    """Comma-separated list you can import into a TradingView watchlist."""
    return ",".join("NSE:" + s.replace("&", "_").replace("-", "_") for s in symbols)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("update", help="download / refresh daily data")
    up.add_argument("--full", action="store_true", help="force full re-download")
    sub.add_parser("scan", help="run the scan on saved data")
    args = ap.parse_args()

    if args.cmd == "update":
        update_prices(full=args.full)
    else:
        res = run_scan(compute_all(load_prices()))
        cols = ["Symbol", "Close", "Chg%", "ADR%", "AvgVol30", "MktCap(B)", "Perf3M%", "Perf6M%"]
        print(res[cols].round(2).to_string(index=False) if not res.empty else "No matches.")
        res.to_csv("scan_results.csv", index=False)
        Path("tradingview_watchlist.txt").write_text(tradingview_list(res["Symbol"]) if not res.empty else "")
        print(f"\n{len(res)} matches. Saved scan_results.csv and tradingview_watchlist.txt")
