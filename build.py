"""Daily job (run by GitHub Actions): refresh prices, then build the site in site/."""
import json
import shutil
from pathlib import Path

import pandas as pd

import scanner
import webpage

def write_chart_data(folder="site"):
    """One small file per stock for app.html: [date, open, high, low, close, volume]."""
    out = Path(folder)
    (out / "d").mkdir(parents=True, exist_ok=True)
    symbols = []
    for ticker, g in scanner.load_prices().groupby("Ticker"):
        g = g.dropna(subset=["Open", "High", "Low", "Close"]).sort_values("Date")
        g = g[(g[["Open", "High", "Low", "Close"]] > 0).all(axis=1)].drop_duplicates("Date", keep="last")
        if g.empty:
            continue
        sym = ticker.removesuffix(".NS")
        rows = [[d.strftime("%Y-%m-%d"), round(o, 2), round(h, 2), round(l, 2), round(c, 2), int(v)]
                for d, o, h, l, c, v in zip(g["Date"], g["Open"], g["High"], g["Low"], g["Close"],
                                            g["Volume"].fillna(0))]
        (out / "d" / f"{sym}.json").write_text(json.dumps(rows, separators=(",", ":")))
        symbols.append(sym)
    (out / "symbols.json").write_text(json.dumps(symbols))
    print(f"Chart data written for {len(symbols)} stocks")


def write_meta(folder="site"):
    """meta.json for app.html: {symbol: [market cap in billion INR, RS rating]}."""
    m = scanner.compute_all(scanner.load_prices())
    caps = json.loads(scanner.MCAP_FILE.read_text()) if scanner.MCAP_FILE.exists() else {}
    meta = {}
    for s, rs in zip(m["Symbol"], m["RS"]):
        mc = (caps.get(s) or {}).get("mc")
        meta[s] = [round(mc / 1e9, 1) if mc and mc > 0 and mc < float("inf") else None,
                   int(rs) if pd.notna(rs) else None]
    (Path(folder) / "meta.json").write_text(json.dumps(meta, separators=(",", ":"), allow_nan=False))
    print(f"Meta written for {len(meta)} stocks")


scanner.update_prices()
Path("site").mkdir(exist_ok=True)
webpage.build_page("site/index.html")
webpage.write_pwa("site")
write_chart_data("site")
write_meta("site")
for name in ("app.html", "firebase-config.js"):  # login app, served at /app.html
    shutil.copy(Path(__file__).parent / name, Path("site") / name)
