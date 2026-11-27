"""Builds a self-contained screener web page (screener.html) from the saved price data.
Filters/sliders run inside the page, so it works offline on a phone."""
import json
import pandas as pd
import scanner

VIEW = 130  # candles per chart

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>NSE Momentum Screener</title>
<style>
:root{--bg:#fff;--card:#f6f7f9;--fg:#15181d;--mut:#6b7280;--bd:#e3e6ea;--up:#14a37f;--dn:#ef4444;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#0e1013;--card:#171a1f;--fg:#e8eaed;--mut:#9aa0a8;--bd:#2a2e35;color-scheme:dark}}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1000px;margin:0 auto;padding:14px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:14px 0 8px}.mut{color:var(--mut);font-size:12px;margin:0 0 10px}
.ctl{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px 14px}
.ctl label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:3px}.ctl b{color:var(--fg)}
input[type=range]{width:100%}select,button,textarea{background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:8px;font-size:14px}
.tw{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}table{border-collapse:collapse;width:100%;font-size:13px;white-space:nowrap}
th,td{padding:7px 10px;text-align:right;border-bottom:1px solid var(--bd)}th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:500}
.up{color:var(--up)}.dn{color:var(--dn)}.lg{display:flex;flex-wrap:wrap;gap:10px;font-size:12px;color:var(--mut);margin:12px 0 8px}
.lg i{display:inline-block;width:12px;height:3px;margin-right:4px;vertical-align:middle}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:8px}.ch{display:flex;justify-content:space-between;padding:2px 4px 4px}
.ax{fill:var(--mut);font-size:9px}textarea{width:100%;box-sizing:border-box;height:60px;margin-top:8px}
</style></head><body><main>
<h1>NSE Momentum Screener</h1><p class="mut">Data as of __DATE__ · only stocks with Price &gt; SMA10 &gt; 20 &gt; 50 &gt; 150 &gt; 200</p>
<div class="ctl">
<label>Min price <b id="vp"></b><input id="mp" type="range" min="0" max="500" step="5" value="20"></label>
<label>Min avg volume (K) <b id="vv"></b><input id="mv" type="range" min="0" max="2000" step="50" value="100"></label>
<label>Min ADR % <b id="va"></b><input id="ma" type="range" min="0" max="10" step=".5" value="3"></label>
<label>Min market cap (B INR) <b id="vm"></b><input id="mm" type="range" min="0" max="500" step="5" value="10"></label>
<label>Sort by<select id="so"><option value="p3">Perf 3M%</option><option value="p6">Perf 6M%</option><option value="adr">ADR%</option><option value="ch">Chg%</option><option value="mc">Mkt cap</option></select></label>
</div>
<h2 id="cnt"></h2><div class="tw"><table id="tb"></table></div>
<button onclick="cp()" style="margin-top:8px">Copy TradingView list</button><textarea id="tv" readonly></textarea>
<div class="lg"><span><i style="background:#f6c744"></i>SMA10</span><span><i style="background:#ff8a3d"></i>20</span><span><i style="background:#4aa3ff"></i>50</span><span><i style="background:#b36bff"></i>150</span><span><i style="background:#8a8a8a"></i>200</span></div>
<div id="gr" class="grid"></div><button id="more" onclick="shown+=8;render()" style="margin:12px 0">Show more charts</button>
</main><script>
const D=__DATA__,$=id=>document.getElementById(id),COL=["#f6c744","#ff8a3d","#4aa3ff","#b36bff","#8a8a8a"];
let shown=8,R=[];const f=(v,d=2)=>v.toFixed(d),cl=v=>v>=0?"up":"dn";
function chart(x,i){const n=x.d.length,bw=354/n,sl=x.d;
 const lo=Math.min(...sl.map(q=>q[2]),...x.m[2].filter(v=>v!=null)),hi=Math.max(...sl.map(q=>q[1])),vm=Math.max(...sl.map(q=>q[4])),Y=v=>6+(hi-v)/(hi-lo)*164;let g="";
 sl.forEach((q,j)=>{const cx=(j+.5)*bw,c=q[3]>=q[0]?"var(--up)":"var(--dn)",vh=q[4]/vm*42;
  g+=`<line x1="${cx}" x2="${cx}" y1="${Y(q[1])}" y2="${Y(q[2])}" stroke="${c}"/><rect x="${cx-bw*.35}" y="${Y(Math.max(q[0],q[3]))}" width="${bw*.7}" height="${Math.max(1,Math.abs(Y(q[0])-Y(q[3])))}" fill="${c}"/><rect x="${cx-bw*.35}" y="${226-vh}" width="${bw*.7}" height="${vh}" fill="${c}" opacity=".5"/>`});
 x.m.forEach((m,j)=>{const p=m.map((v,q)=>v==null?"":`${(q+.5)*bw},${Y(v)}`).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="${COL[j]}" stroke-width="1.2" clip-path="url(#c${i})"/>`});
 for(let t=0;t<5;t++){const v=lo+(hi-lo)*t/4;g+=`<text x="358" y="${Y(v)+3}" class="ax">${v.toFixed(0)}</text>`}
 let last="";D.dates.forEach((d,j)=>{if(d.slice(0,7)!==last){last=d.slice(0,7);if(j>0)g+=`<text x="${(j+.5)*bw}" y="229" class="ax">${d.slice(5,7)}/${d.slice(2,4)}</text>`}});
 const y=Y(x.c);return `<div class="card"><div class="ch"><b>${x.s}</b><span class="${cl(x.ch)}">${f(x.c)} (${x.ch>=0?"+":""}${f(x.ch)}%)</span></div><svg viewBox="0 0 400 232" width="100%"><clipPath id="c${i}"><rect width="354" height="172"/></clipPath>${g}<rect x="356" y="${y-7}" width="44" height="14" rx="2" fill="${x.ch>=0?"var(--up)":"var(--dn)"}"/><text x="378" y="${y+3}" text-anchor="middle" fill="#fff" font-size="9">${f(x.c,1)}</text></svg></div>`}
function render(reset){if(reset)shown=8;
 const mp=+$("mp").value,mv=+$("mv").value,ma=+$("ma").value,mm=+$("mm").value,k=$("so").value;
 $("vp").textContent=mp;$("vv").textContent=mv;$("va").textContent=ma;$("vm").textContent=mm;
 R=D.rows.filter(x=>x.c>mp&&x.v>mv*1000&&x.adr>ma&&(x.mc==null||x.mc>=mm)).sort((a,b)=>(b[k]??-1e9)-(a[k]??-1e9));
 $("cnt").textContent=R.length+" stocks match";
 $("tb").innerHTML="<tr><th>Symbol</th><th>Close</th><th>Chg%</th><th>ADR%</th><th>AvgVol</th><th>MktCap(B)</th><th>3M%</th><th>6M%</th></tr>"+R.map(x=>`<tr><td><b>${x.s}</b></td><td>${f(x.c)}</td><td class="${cl(x.ch)}">${f(x.ch)}</td><td>${f(x.adr)}</td><td>${x.v>=1e6?f(x.v/1e6)+"M":f(x.v/1e3,0)+"K"}</td><td>${x.mc==null?"-":f(x.mc,1)}</td><td class="${cl(x.p3)}">${f(x.p3,1)}</td><td class="${cl(x.p6)}">${f(x.p6,1)}</td></tr>`).join("");
 $("tv").value=R.map(x=>"NSE:"+x.s.replace(/[&-]/g,"_")).join(",");
 $("gr").innerHTML=R.slice(0,shown).map(chart).join("");$("more").style.display=R.length>shown?"":"none"}
function cp(){const t=$("tv");t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand("copy")}}
["mp","mv","ma","mm"].forEach(i=>$(i).oninput=()=>render(1));$("so").onchange=()=>render(1);render(1);
</script></body></html>"""


def build_page(path="screener.html", log=print):
    prices = scanner.load_prices()
    m = scanner.compute_all(prices)
    loose = scanner.apply_filters(m, min_price=10, min_avg_vol=50_000, min_adr=2.0, ma_stack=True)
    log(f"{len(loose)} stocks pass the loose filters; fetching market caps (first run takes a while) ...")
    caps = scanner.get_market_caps(loose["Symbol"].tolist())
    by = {t: g.sort_values("Date") for t, g in prices.groupby("Ticker")}
    rows, dates = [], []
    for _, r in loose.iterrows():
        g = by[r["Symbol"] + ".NS"]
        t = g.tail(VIEW)
        if not dates:
            dates = [d.strftime("%Y-%m-%d") for d in t["Date"]]
        if len(t) != len(dates):
            continue
        sm = [[None if pd.isna(v) else round(float(v), 2) for v in g["Close"].rolling(n).mean().tail(VIEW)]
              for n in scanner.SMA_LENGTHS]
        mc = caps.get(r["Symbol"])
        rows.append(dict(
            s=r["Symbol"], c=round(r["Close"], 2), ch=round(r["Chg%"], 2), adr=round(r["ADR%"], 2),
            v=int(r["AvgVol30"]), mc=None if not mc else round(mc / 1e9, 1),
            p3=round(r["Perf3M%"], 1), p6=round(r["Perf6M%"], 1),
            d=t[["Open", "High", "Low", "Close", "Volume"]].round(2).values.tolist(), m=sm))
    html = TEMPLATE.replace("__DATE__", prices["Date"].max().strftime("%d %b %Y")).replace(
        "__DATA__", json.dumps({"dates": dates, "rows": rows}, separators=(",", ":")))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    log(f"Saved {path} ({len(html) / 1e6:.1f} MB, {len(rows)} stocks)")
    return path
