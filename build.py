"""Daily job (run by GitHub Actions): refresh prices, then build the site in site/."""
import io
import json
import shutil
from pathlib import Path

import pandas as pd
import requests

import scanner
import breadth
import earnings
import rotation
import swing
import webpage

def write_chart_data(folder="site"):
    """One small file per stock for app.html: [date, open, high, low, close, volume]."""
    out = Path(folder)
    (out / "d").mkdir(parents=True, exist_ok=True)
    symbols = []
    for ticker, g in scanner.load_prices().groupby("Ticker"):
        g = g.dropna(subset=["Open", "High", "Low", "Close"]).sort_values("Date")
        g = g[(g[["Open", "High", "Low", "Close"]] > 0).all(axis=1)].drop_duplicates("Date", keep="last")
        ohlcv = g[["Open", "High", "Low", "Close", "Volume"]]
        g = g[~(ohlcv.eq(ohlcv.shift()).all(axis=1) & (g["Volume"] > 0))]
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


def write_names(folder="site"):
    """names.json for app.html: {symbol: company name}. Never stops the build."""
    cache = scanner.DATA_DIR / "names.json"
    names = json.loads(cache.read_text()) if cache.exists() else {}
    for url in scanner.NSE_LIST_URLS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            df.columns = [c.strip() for c in df.columns]
            names = dict(zip(df["SYMBOL"].astype(str).str.strip(),
                             df["NAME OF COMPANY"].astype(str).str.strip()))
            cache.write_text(json.dumps(names))
            break
        except Exception as e:
            print(f"Company names not downloaded: {e}")
    (Path(folder) / "names.json").write_text(json.dumps(names, separators=(",", ":")))
    print(f"Names written for {len(names)} stocks")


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
try:  # most traded stocks first
    p = scanner.load_prices()
    p = p[p["Date"] >= p["Date"].max() - pd.Timedelta(days=45)]
    turnover = (p["Close"] * p["Volume"]).groupby(p["Ticker"]).mean().sort_values(ascending=False)
    earnings.update([t.removesuffix(".NS") for t in turnover.index])
except Exception as e:
    print(f"Result dates skipped: {e}")
(Path("site") / "earnings.json").write_text(json.dumps(earnings.load(), separators=(",", ":")))
webpage.build_page("site/screener.html")
webpage.write_pwa("site")
write_chart_data("site")
write_meta("site")
write_names("site")
for name in ("app.html", "firebase-config.js", "ui.js"):  # login app, served at /app.html
    shutil.copy(Path(__file__).parent / name, Path("site") / name)
shutil.copytree(Path(__file__).parent / "vendor", Path("site") / "vendor", dirs_exist_ok=True)  # chart libraries
swing.write("site")
rotation.write("site")
breadth.write("site")
# Security: allowed sources (CSP) and no framing. Add a new outside service here before app.html uses it.
SECURITY = """<!-- Only these sources may run or receive data. Add a new outside service here before using it. -->
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline' https://www.gstatic.com https://apis.google.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://img.logo.dev https://*.googleusercontent.com; font-src 'self' data:; connect-src 'self' https://*.googleapis.com https://nse-fyers.scanchart.workers.dev; frame-src 'self' https://nse-dashboard-8426c.firebaseapp.com https://accounts.google.com; object-src 'none'; base-uri 'none'; form-action 'self'">
<!-- Clickjacking: show nothing if another page puts this one in a frame. -->
<script>if(window.top!==window.self)document.documentElement.style.display="none"</script>
"""
page = Path("site") / "app.html"
text, charset = page.read_text(encoding="utf-8"), '<meta charset="utf-8">\n'
if charset not in text:
    raise SystemExit("app.html: charset tag not found, security tags not added")
page.write_text(text.replace(charset, charset + SECURITY, 1), encoding="utf-8")
# Copy last: the writers above add their tab scripts to app.html.
shutil.copy(Path("site") / "app.html", Path("site") / "index.html")  # main link opens the dashboard
