"""Sector Rotation tab: writes rotation.json and adds rotation.js to the built app.html."""
import json
import shutil
from pathlib import Path

import pandas as pd
import yfinance as yf

import scanner
from swing import BENCH, num


# Left out of the rotation chart.
SKIP = {"Commodities", "Consumption", "Media", "MNC", "Mobility"}


def nifty500(start):
    """Nifty 500 daily closes from Yahoo."""
    raw = yf.download("^CRSLDX", start=start, auto_adjust=False, progress=False)
    s = raw["Close"].squeeze("columns").dropna()
    if len(s) < 130:
        raise ValueError("Nifty 500 history not available")
    return s


def summary(prices, indices, bench):
    """Each sector vs the market: level = ratio vs its 50-day mean, mom = 10-day change of level."""
    close = prices.pivot_table(index="Date", columns="Ticker", values="Close").sort_index()
    close.columns = close.columns.str.removesuffix(".NS")
    close = close.ffill(limit=5)
    ret = close.pct_change(fill_method=None)
    ret = ret.where(ret.abs() < 0.5)  # ignore bad ticks
    market = bench.reindex(close.index).ffill()
    out = []
    for name, syms in indices.items():
        cols = [s for s in syms if s in close.columns]
        if name in BENCH or name.removeprefix("Nifty ").removeprefix("India ") in SKIP or len(cols) < 3:
            continue
        sec = (1 + ret[cols].mean(axis=1).fillna(0)).cumprod()
        ratio = sec / market
        level = 100 * (ratio / ratio.rolling(50).mean() - 1)
        mom = level - level.shift(10)
        if pd.isna(mom.iloc[-1]):
            continue
        x, y = level.iloc[-1], mom.iloc[-1]
        quad = ("Leading" if y >= 0 else "Weakening") if x >= 0 else ("Improving" if y >= 0 else "Lagging")
        perf = {k: num(100 * (sec.iloc[-1] / sec.iloc[-1 - n] - 1)) if len(sec) > n else None
                for k, n in (("w1", 5), ("m1", 21), ("m3", 63))}
        trail = [[num(level.iloc[i], 2), num(mom.iloc[i], 2)] for i in range(-61, 0, 5)
                 if len(level) >= -i and not pd.isna(mom.iloc[i])]
        month = (100 * ((1 + ret[cols].tail(21).fillna(0)).prod() - 1))[close[cols].iloc[-1].notna()]
        top = [[s, num(close[s].iloc[-1], 2), num(v)] for s, v in month.sort_values(ascending=False).head(5).items()]
        out.append(dict(name=name, quad=quad, x=num(x, 2), y=num(y, 2), trail=trail, top=top, **perf))
    out.sort(key=lambda s: s["x"] + s["y"], reverse=True)
    return out


def write(folder="site", log=print):
    """Never stops the build."""
    try:
        out = Path(folder)
        prices = scanner.load_prices()
        indices = json.loads((scanner.DATA_DIR / "indices.json").read_text())
        data = dict(date=prices["Date"].max().strftime("%d %b %Y"), sectors=summary(prices, indices, nifty500(prices["Date"].min())))
        (out / "rotation.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
        shutil.copy(Path(__file__).parent / "rotation.js", out / "rotation.js")
        app = out / "app.html"
        html = app.read_text(encoding="utf-8")
        app.write_text(html.replace("</body>", '<script src="rotation.js"></script>\n</body>'), encoding="utf-8")
        log(f"Rotation tab written: {len(data['sectors'])} sectors")
    except Exception as e:
        log(f"Rotation tab skipped: {e}")
