"""Builds a self-contained screener web page from the saved price data.
Filters, search, list/chart view and period buttons all run inside the page."""
import json
import pandas as pd
import scanner

VIEW = 252  # candles stored per stock (about 1 year)

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>NSE Momentum Screener</title>
<style>
:root{--bg:#fff;--card:#f6f7f9;--fg:#15181d;--mut:#6b7280;--bd:#e3e6ea;--up:#14a37f;--dn:#ef4444;color-scheme:light}
@media(prefers-color-scheme:dark){:root{--bg:#0e1013;--card:#171a1f;--fg:#e8eaed;--mut:#9aa0a8;--bd:#2a2e35;color-scheme:dark}}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:720px;margin:0 auto;padding:12px;padding-top:max(12px,env(safe-area-inset-top))}
h1{font-size:19px;margin:0 0 2px}.mut{color:var(--mut);font-size:12px}
input,select,button,textarea{font-size:16px;background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:8px}
#q{width:100%;box-sizing:border-box;margin:8px 0}
details{border:1px solid var(--bd);border-radius:10px;padding:8px 10px;margin-bottom:8px}summary{cursor:pointer;font-weight:600}
.ctl{display:grid;grid-template-columns:1fr 1fr;gap:10px 14px;margin-top:10px}
.ctl label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:3px}.ctl b{color:var(--fg)}.ctl input[type=range]{width:100%;padding:0}
.seg{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}.seg button{padding:6px 12px;font-size:14px}.seg .on{background:var(--fg);color:var(--bg)}
.tw{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}table{border-collapse:collapse;width:100%;font-size:13px;white-space:nowrap}
th,td{padding:7px 9px;text-align:right;border-bottom:1px solid var(--bd)}th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:500}tr[onclick]{cursor:pointer}
.up{color:var(--up)}.dn{color:var(--dn)}.grid{display:grid;grid-template-columns:1fr;gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:8px}.ch{display:flex;justify-content:space-between;padding:2px 4px}
.ax{fill:var(--mut);font-size:9px}textarea{width:100%;box-sizing:border-box;height:60px;margin-top:8px}
.md{display:none;position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:9;overflow:auto;padding:env(safe-area-inset-top) 8px env(safe-area-inset-bottom)}
.mb{background:var(--bg);border-radius:12px;margin:12px auto;max-width:720px;padding:10px}.st{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:12px;margin:6px 0}.st div{background:var(--card);border-radius:6px;padding:5px;text-align:center}
</style></head><body><main>
<h1>NSE Momentum Screener</h1><div class="mut">Data as of __DATE__</div>
<input id="q" type="search" placeholder="Search symbol, e.g. RAYMOND">
<details open><summary>Filters</summary><div class="ctl">
<label>Min price <b id="vp"></b><input id="mp" type="range" min="0" max="500" step="5" value="20"></label>
<label>Min avg volume (K) <b id="vv"></b><input id="mv" type="range" min="0" max="2000" step="50" value="100"></label>
<label>Min ADR % <b id="va"></b><input id="ma" type="range" min="0" max="10" step=".5" value="3"></label>
<label>Min mkt cap (B INR) <b id="vm"></b><input id="mm" type="range" min="0" max="500" step="5" value="10"></label>
<label>Within % of 52W high <b id="vf"></b><input id="fh" type="range" min="5" max="100" step="5" value="100"></label>
<label>Min volume spike (x avg) <b id="vs"></b><input id="vsl" type="range" min="0" max="5" step=".5" value="0"></label>
<label>Sort by<select id="so"><option value="p3">Perf 3M%</option><option value="p1">Perf 1M%</option><option value="p6">Perf 6M%</option><option value="fh">Near 52W high</option><option value="vr">Volume spike</option><option value="adr">ADR%</option><option value="ch">Chg%</option><option value="mc">Mkt cap</option></select></label>
<label>SMA stack<span style="font-size:14px;color:var(--fg)"><input id="sk" type="checkbox" checked style="width:auto"> 10&gt;20&gt;50&gt;150&gt;200</span></label>
</div></details>
<div class="seg" id="vw"><button id="bc" onclick="setV('c')">Charts</button><button id="bl" onclick="setV('l')">List</button></div>
<div class="seg" id="pb"></div>
<div class="mut" id="cnt" style="margin-bottom:6px"></div>
<div class="tw" id="tw"><table id="tb"></table></div><div id="gr" class="grid"></div>
<button id="more" onclick="shown+=8;render()" style="margin:12px 0">Show more charts</button>
<details><summary>TradingView list</summary><button onclick="cp()" style="margin-top:8px">Copy list</button><textarea id="tv" readonly></textarea></details>
</main>
<div class="md" id="md" onclick="if(event.target===this)closeM()"><div class="mb"><div id="mh"></div><div class="seg" id="pm"></div><div id="ms"></div>
<button onclick="closeM()" style="width:100%;margin-top:8px">Close</button></div></div>
<script>
const D=__DATA__,$=id=>document.getElementById(id),COL=["#f6c744","#ff8a3d","#4aa3ff","#b36bff","#8a8a8a"],PER={"1W":5,"1M":21,"3M":63,"6M":126,"YTD":0,"1Y":999};
let shown=8,R=[],per="YTD",view="c",M=-1;
const f=(v,d=2)=>v==null?"-":v.toFixed(d),cl=v=>v>=0?"up":"dn",sg=v=>(v>=0?"+":"")+f(v);
function nDays(){if(per==="YTD"){const y=D.dates[D.dates.length-1].slice(0,4);return D.dates.filter(d=>d.slice(0,4)===y).length}return Math.min(PER[per],D.dates.length)}
function chart(x,i,T){T=T||232;const N=Math.max(2,nDays()),PH=T-60,a=D.dates.length-N,sl=x.d.slice(a),dt=D.dates.slice(a),bw=354/N;
 const s50=x.m[2].slice(a).filter(v=>v!=null),lo=Math.min(...sl.map(q=>q[2]),...s50),hi=Math.max(...sl.map(q=>q[1])),vm=Math.max(...sl.map(q=>q[4]))||1,Y=v=>6+(hi-v)/((hi-lo)||1)*(PH-8);let g="";
 sl.forEach((q,j)=>{const cx=(j+.5)*bw,c=q[3]>=q[0]?"var(--up)":"var(--dn)",vh=q[4]/vm*42;
  g+=`<line x1="${cx}" x2="${cx}" y1="${Y(q[1])}" y2="${Y(q[2])}" stroke="${c}"/><rect x="${cx-bw*.35}" y="${Y(Math.max(q[0],q[3]))}" width="${bw*.7}" height="${Math.max(1,Math.abs(Y(q[0])-Y(q[3])))}" fill="${c}"/><rect x="${cx-bw*.35}" y="${T-6-vh}" width="${bw*.7}" height="${vh}" fill="${c}" opacity=".5"/>`});
 x.m.forEach((m,j)=>{const p=m.slice(a).map((v,q)=>v==null?"":`${(q+.5)*bw},${Y(v)}`).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="${COL[j]}" stroke-width="1.2" clip-path="url(#c${i}t${T})"/>`});
 for(let t=0;t<5;t++){const v=lo+(hi-lo)*t/4;g+=`<text x="358" y="${Y(v)+3}" class="ax">${f(v,v<100?1:0)}</text>`}
 if(N<=30){const st=Math.ceil(N/5);dt.forEach((d,j)=>{if(j%st===0)g+=`<text x="${(j+.5)*bw}" y="${T-1}" class="ax">${d.slice(8)}/${d.slice(5,7)}</text>`})}
 else{let last="";dt.forEach((d,j)=>{const m=d.slice(0,7);if(m!==last){last=m;if(j>2)g+=`<text x="${(j+.5)*bw}" y="${T-1}" class="ax">${d.slice(5,7)}/${d.slice(2,4)}</text>`}})}
 const y=Y(x.c);return `<svg viewBox="0 0 400 ${T}" width="100%"><clipPath id="c${i}t${T}"><rect width="354" height="${PH}"/></clipPath>${g}<rect x="356" y="${y-7}" width="44" height="14" rx="2" fill="${x.ch>=0?"var(--up)":"var(--dn)"}"/><text x="378" y="${y+3}" text-anchor="middle" fill="#fff" font-size="9">${f(x.c,1)}</text></svg>`}
const card=(x,i)=>`<div class="card" onclick="openM(${i})"><div class="ch"><b>${x.s}</b><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div><div class="mut" style="padding:0 4px">${f(x.fh,1)}% from 52W high · vol ${f(x.vr,1)}x</div>${chart(x,i)}</div>`;
function seg(){const h=Object.keys(PER).map(k=>`<button class="${k===per?"on":""}" onclick="setP('${k}')">${k}</button>`).join("");$("pb").innerHTML=h;$("pm").innerHTML=h;
 $("bc").className=view==="c"?"on":"";$("bl").className=view==="l"?"on":""}
function setP(p){per=p;seg();render();if(M>=0)openM(M)}
function setV(v){view=v;seg();render()}
function openM(i){M=i;const x=R[i];$("mh").innerHTML=`<div class="ch"><b style="font-size:17px">${x.s}</b><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>`;
 $("ms").innerHTML=`<div class="st"><div>ADR<br><b>${f(x.adr)}%</b></div><div>Avg vol<br><b>${x.v>=1e6?f(x.v/1e6)+"M":f(x.v/1e3,0)+"K"}</b></div><div>Mkt cap<br><b>${f(x.mc,1)}B</b></div><div>Vol spike<br><b>${f(x.vr,1)}x</b></div><div>1M<br><b class="${cl(x.p1)}">${f(x.p1,1)}%</b></div><div>3M<br><b class="${cl(x.p3)}">${f(x.p3,1)}%</b></div><div>6M<br><b class="${cl(x.p6)}">${f(x.p6,1)}%</b></div><div>52W high<br><b>${f(x.fh,1)}%</b></div></div>`+chart(x,"m",440);
 $("md").style.display="block";document.body.style.overflow="hidden"}
function closeM(){M=-1;$("md").style.display="none";document.body.style.overflow=""}
function render(reset){if(reset)shown=8;
 const g=id=>+$(id).value,mp=g("mp"),mv=g("mv"),ma=g("ma"),mm=g("mm"),fh=g("fh"),vs=g("vsl"),k=$("so").value,q=$("q").value.trim().toUpperCase(),sk=$("sk").checked;
 $("vp").textContent=mp;$("vv").textContent=mv;$("va").textContent=ma;$("vm").textContent=mm;$("vf").textContent=fh>=100?"off":fh;$("vs").textContent=vs?vs+"x":"off";
 R=D.rows.filter(x=>x.c>mp&&x.v>mv*1000&&x.adr>ma&&(x.mc==null||x.mc>=mm)&&(fh>=100||-x.fh<=fh)&&(x.vr||0)>=vs&&(!sk||x.st)&&(!q||x.s.includes(q))).sort((a,b)=>(b[k]??-1e9)-(a[k]??-1e9));
 $("cnt").textContent=R.length+" stocks match";
 $("tw").style.display=view==="l"?"":"none";$("gr").style.display=view==="c"?"":"none";$("more").style.display=view==="c"&&R.length>shown?"":"none";
 $("tb").innerHTML=view==="l"?"<tr><th>Symbol</th><th>Close</th><th>Chg%</th><th>ADR%</th><th>Vol x</th><th>52W hi%</th><th>1M%</th><th>3M%</th><th>6M%</th><th>MktCap(B)</th></tr>"+R.map((x,i)=>`<tr onclick="openM(${i})"><td><b>${x.s}</b></td><td>${f(x.c)}</td><td class="${cl(x.ch)}">${f(x.ch)}</td><td>${f(x.adr)}</td><td>${f(x.vr,1)}</td><td>${f(x.fh,1)}</td><td class="${cl(x.p1)}">${f(x.p1,1)}</td><td class="${cl(x.p3)}">${f(x.p3,1)}</td><td class="${cl(x.p6)}">${f(x.p6,1)}</td><td>${f(x.mc,1)}</td></tr>`).join(""):"";
 $("gr").innerHTML=view==="c"?R.slice(0,shown).map(card).join(""):"";
 $("tv").value=R.map(x=>"NSE:"+x.s.replace(/[&-]/g,"_")).join(",")}
function cp(){const t=$("tv");t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand("copy")}}
["mp","mv","ma","mm","fh","vsl","q"].forEach(i=>$(i).oninput=()=>render(1));$("so").onchange=()=>render(1);$("sk").onchange=()=>render(1);seg();render(1);
</script></body></html>"""


def r(v, d=2):
    return None if pd.isna(v) else round(float(v), d)


def build_page(path="screener.html", log=print):
    prices = scanner.load_prices()
    m = scanner.compute_all(prices)
    # loose set: Close > SMA50 > SMA150 > SMA200 (the "full stack" box in the page narrows it further)
    loose = m[(m["Close"] > 10) & (m["AvgVol30"] > 50_000) & (m["ADR%"] > 2.0)
              & (m["Close"] > m["SMA50"]) & (m["SMA50"] > m["SMA150"]) & (m["SMA150"] > m["SMA200"])]
    log(f"{len(loose)} stocks pass the loose filters; fetching market caps (first run takes a while) ...")
    caps = scanner.get_market_caps(loose["Symbol"].tolist())
    by = {t: g.sort_values("Date") for t, g in prices.groupby("Ticker")}
    ref = max((by[s + ".NS"] for s in loose["Symbol"]), key=len).tail(VIEW) if len(loose) else None
    dates = [d.strftime("%Y-%m-%d") for d in ref["Date"]] if ref is not None else []
    rows = []
    for _, x in loose.iterrows():
        g = by[x["Symbol"] + ".NS"]
        t = g.tail(VIEW)
        if len(t) != len(dates):
            continue  # too little history (new listing)
        sm = [[r(v) for v in g["Close"].rolling(n).mean().tail(VIEW)] for n in scanner.SMA_LENGTHS]
        mc = caps.get(x["Symbol"])
        stack = x["Close"] > x["SMA10"] > x["SMA20"] > x["SMA50"] > x["SMA150"] > x["SMA200"]
        rows.append(dict(
            s=x["Symbol"], c=r(x["Close"]), ch=r(x["Chg%"]), adr=r(x["ADR%"]), v=int(x["AvgVol30"]),
            mc=None if not mc else r(mc / 1e9, 1), p1=r(x["Perf1M%"], 1), p3=r(x["Perf3M%"], 1),
            p6=r(x["Perf6M%"], 1), fh=r(x["FromHigh%"], 1), vr=r(x["VolRatio"]), st=int(stack),
            d=t[["Open", "High", "Low", "Close", "Volume"]].round(2).values.tolist(), m=sm))
    html = TEMPLATE.replace("__DATE__", prices["Date"].max().strftime("%d %b %Y")).replace(
        "__DATA__", json.dumps({"dates": dates, "rows": rows}, separators=(",", ":")))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    log(f"Saved {path} ({len(html) / 1e6:.1f} MB, {len(rows)} stocks)")
    return path
