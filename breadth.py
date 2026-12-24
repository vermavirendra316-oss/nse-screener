"""Market Breadth tab: writes breadth.json and adds breadth.js to the built app.html."""
import json
import shutil
from pathlib import Path

import scanner

DAYS = 252


def summary(prices):
    wide = {k: prices.pivot_table(index="Date", columns="Ticker", values=k).sort_index()
            for k in ("Close", "High", "Low", "Volume")}
    close = wide["Close"]
    liquid = (close.ffill(limit=5).iloc[-1] > 10) & (wide["Volume"].tail(30).mean() > 50_000)
    cols = liquid[liquid].index
    close, high, low = close[cols], wide["High"][cols], wide["Low"][cols]
    series = {}
    for n in (20, 50, 200):
        sma = close.rolling(n).mean()
        valid = sma.notna().sum(axis=1)
        series[f"p{n}"] = (100 * (close > sma).sum(axis=1) / valid.where(valid > 0)).round(1)
    chg = close.pct_change(fill_method=None)
    series["adv"] = (chg > 0).sum(axis=1)
    series["dec"] = (chg < 0).sum(axis=1)
    series["up4"] = (chg >= 0.04).sum(axis=1)
    series["dn4"] = (chg <= -0.04).sum(axis=1)
    series["nh"] = (high >= high.rolling(252).max()).sum(axis=1)
    series["nl"] = (low <= low.rolling(252).min()).sum(axis=1)
    out = {k: [None if v != v else v for v in s.tail(DAYS).tolist()] for k, s in series.items()}
    out["dates"] = [d.strftime("%Y-%m-%d") for d in close.index[-DAYS:]]
    out["stocks"] = len(cols)
    return out


def write(folder="site", log=print):
    """Never stops the build."""
    try:
        out = Path(folder)
        data = summary(scanner.load_prices())
        (out / "breadth.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
        shutil.copy(Path(__file__).parent / "breadth.js", out / "breadth.js")
        app = out / "app.html"
        html = app.read_text(encoding="utf-8")
        app.write_text(html.replace("</body>", '<script src="breadth.js"></script>\n</body>'), encoding="utf-8")
        log(f"Breadth tab written: {data['stocks']} stocks")
    except Exception as e:
        log(f"Breadth tab skipped: {e}")
