"""Official daily index candles from NSE's "all indices" file, kept between runs in data/."""
import io
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

import scanner

URL = "https://nsearchives.nseindia.com/content/indices/ind_close_all_{:%d%m%Y}.csv"
COLS = ["Open", "High", "Low", "Close", "Volume"]
SOURCE = ["Open Index Value", "High Index Value", "Low Index Value", "Closing Index Value", "Volume"]
WARMUP = 320   # calendar days before the first chart date, so SMA 200 is filled from the start
BATCH = 40     # stop asking after a whole batch fails: NSE is then refusing this machine

# Names in NSE's file that differ from the names used on the site.
ALIASES = {
    "Bank Nifty": ["Nifty Bank"],
    "Nifty Healthcare": ["Nifty Healthcare Index"],
    "Nifty Defence": ["Nifty India Defence"],
    "Nifty Infra": ["Nifty Infrastructure"],
    "Nifty Consumption": ["Nifty India Consumption"],
    "Nifty EV & New Age Auto": ["Nifty EV & New Age Automotive"],
    "Nifty Tourism": ["Nifty India Tourism"],
    "Nifty Fin Services ex-Bank": ["Nifty Financial Services Ex-Bank"],
}


def key(name):
    return "".join(ch for ch in str(name).lower().replace("&", "and") if ch.isalnum())


def parse(text):
    """One day's file as rows of Key, Open, High, Low, Close, Volume."""
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]
    out = df[SOURCE].apply(pd.to_numeric, errors="coerce")
    out.columns = COLS
    for c in ("Open", "High", "Low"):  # some indices publish "-" here
        out[c] = out[c].fillna(out["Close"])
    out["Volume"] = out["Volume"].fillna(0)
    out.insert(0, "Key", df["Index Name"].map(key))
    return out.dropna(subset=["Close"])


def fetch(day):
    """Rows for one day, an empty frame if NSE has no file (holiday), None if the request failed."""
    try:
        res = requests.get(URL.format(day), headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        if res.status_code == 404:
            return pd.DataFrame(columns=["Key", *COLS])
        res.raise_for_status()
        return parse(res.text)
    except Exception:
        return None


def load(dates, names, log=print, get=fetch, today=None):
    """{site index name: candles indexed by date}. Never stops the build."""
    try:
        return _load(pd.to_datetime(dates), names, log, get, today or pd.Timestamp.today().normalize())
    except Exception as e:
        log(f"NSE index data skipped: {e}")
        return {}


def _load(when, names, log, get, today):
    scanner.DATA_DIR.mkdir(exist_ok=True)
    cache, holidays = scanner.DATA_DIR / "index_history.csv.gz", scanner.DATA_DIR / "index_holidays.txt"
    old = pd.read_csv(cache, parse_dates=["Date"]) if cache.exists() else pd.DataFrame(columns=["Date", "Key", *COLS])
    closed = set(holidays.read_text().split()) if holidays.exists() else set()
    have = set(old["Date"])
    before = pd.bdate_range(when[0] - pd.Timedelta(days=WARMUP), when[0] - pd.Timedelta(days=1))
    # Stock dates also cover special weekend sessions.
    need = sorted(d for d in set(before) | set(when) if d not in have and f"{d:%Y-%m-%d}" not in closed)
    new, failed = [], 0
    with ThreadPoolExecutor(8) as pool:
        for i in range(0, len(need), BATCH):
            batch = need[i:i + BATCH]
            got = list(pool.map(get, batch))
            for day, df in zip(batch, got):
                if df is None:
                    failed += 1
                elif len(df):
                    new.append(df.assign(Date=day))
                elif (today - day).days > 5:  # a recent file may simply not be published yet
                    closed.add(f"{day:%Y-%m-%d}")
            if all(df is None for df in got):
                log("NSE index files are not reachable, stopping")
                break
    frames = [f for f in [old, *new] if len(f)]
    if not frames:
        return {}
    data = pd.concat(frames, ignore_index=True)
    data = data[data["Date"] >= when[0] - pd.Timedelta(days=WARMUP)].sort_values(["Date", "Key"])
    data.to_csv(cache, index=False)
    holidays.write_text("\n".join(sorted(closed)))
    log(f"NSE index files: {len(new)} new days, {failed} failed, {data['Date'].nunique()} days stored")

    groups = {k: g.set_index("Date")[COLS].astype(float) for k, g in data.groupby("Key")}
    out, missing = {}, []
    for name in names:
        g = next((groups[key(n)] for n in [name, *ALIASES.get(name, [])] if key(n) in groups), None)
        # Only a series that covers the whole chart and reaches the latest day replaces the other sources.
        if g is None or g.index[0] > when[0] or g.index[-1] < when[-1]:
            missing.append(name)
        else:
            out[name] = g
    log(f"NSE index data: {len(out)} of {len(names)} indices")
    if missing:
        log("  Not from NSE (name not found or history incomplete): " + ", ".join(missing))
    return out
