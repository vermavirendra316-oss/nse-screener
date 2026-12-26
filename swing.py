"""Swing Trade tab: writes swing.json and adds swing.js to the built app.html."""
import json
import shutil
from pathlib import Path

import pandas as pd

import scanner

BENCH = {"Nifty 50", "Nifty Midcap 100"}  # broad indices, not themes


def num(v, d=1):
    return None if pd.isna(v) else round(float(v), d)


def light(p20, p50):
    """Market light: share of stocks above SMA20 and SMA50."""
    if p20 >= 50 and p50 >= 50:
        return "G"
    if p20 < 40 and p50 < 40:
        return "R"
    return "Y"


def summary(m, indices, market=None):
    """m = scanner.compute_all() output, indices = {name: [symbols]},
    market = the Screener's market light, so both tabs agree."""
    liquid = m[(m["Close"] > 10) & (m["AvgVol30"] > 50_000)]
    p20 = 100 * float((liquid["Close"] > liquid["SMA20"]).mean())
    p50 = 100 * float((liquid["Close"] > liquid["SMA50"]).mean())
    by = m.set_index("Symbol")
    themes = []
    for name, syms in indices.items():
        g = by[by.index.isin(syms)]
        if name in BENCH or len(g) < 3:
            continue
        t20 = 100 * float((g["Close"] > g["SMA20"]).mean())
        rs = g["RS"].mean()
        leaders = g[g["Close"] > g["SMA50"]].sort_values("RS", ascending=False).head(8)
        themes.append(dict(
            name=name, rs=num(rs, 0), p20=num(t20, 0), m1=num(g["Perf1M%"].mean()),
            light="G" if t20 >= 60 else "Y" if t20 >= 40 else "R",
            stocks=[[s, num(x["Close"], 2), num(x["Chg%"], 2), num(x["RS"], 0)]
                    for s, x in leaders.iterrows()]))
    themes.sort(key=lambda t: t["rs"] or 0, reverse=True)
    head = market or dict(light=light(p20, p50), p20=num(p20, 0), p50=num(p50, 0))
    return dict(**head, themes=themes)


def write(folder="site", log=print):
    """Never stops the build."""
    try:
        out = Path(folder)
        prices = scanner.load_prices()
        indices = json.loads((scanner.DATA_DIR / "indices.json").read_text())
        mf = scanner.DATA_DIR / "market.json"
        market = json.loads(mf.read_text()) if mf.exists() else None
        data = summary(scanner.compute_all(prices), indices, market)
        data["date"] = prices["Date"].max().strftime("%d %b %Y")
        (out / "swing.json").write_text(json.dumps(data, separators=(",", ":"), allow_nan=False))
        shutil.copy(Path(__file__).parent / "swing.js", out / "swing.js")
        app = out / "app.html"
        html = app.read_text(encoding="utf-8")
        app.write_text(html.replace("</body>", '<script src="swing.js"></script>\n</body>'), encoding="utf-8")
        log(f"Swing tab written: {len(data['themes'])} themes")
    except Exception as e:
        log(f"Swing tab skipped: {e}")
