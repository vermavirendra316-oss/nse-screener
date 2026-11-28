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
:root{--bg:#fff;--card:#f2f2f2;--fg:#000;--mut:#666;--bd:#d9d9d9;--up:#0a9d74;--dn:#e5322d;color-scheme:light}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#000;--card:#111;--fg:#fff;--mut:#9a9a9a;--bd:#2a2a2a;--up:#26c99a;--dn:#ff5a52;color-scheme:dark}}
:root[data-theme=dark]{--bg:#000;--card:#111;--fg:#fff;--mut:#9a9a9a;--bd:#2a2a2a;--up:#26c99a;--dn:#ff5a52;color-scheme:dark}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1400px;margin:0 auto;padding:8px 6px;padding-top:max(8px,env(safe-area-inset-top))}
h1{font-size:19px;margin:0 0 2px}.mut{color:var(--mut);font-size:12px}.top{display:flex;justify-content:space-between;align-items:flex-start}
input,select,button,textarea{font-size:16px;background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:8px}
#q{width:100%;box-sizing:border-box;margin:8px 0}details{border:1px solid var(--bd);border-radius:10px;padding:8px 10px;margin-bottom:8px}summary{cursor:pointer;font-weight:600}
.ctl{display:grid;grid-template-columns:1fr 1fr;gap:10px 14px;margin-top:10px}.ctl label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:3px}.ctl b{color:var(--fg)}
.r2{display:flex;gap:6px;align-items:center}.r2 select{padding:4px}.r2 input{flex:1;min-width:0;padding:0}
.seg{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0;align-items:center;position:relative}.seg button,.seg select{padding:6px 12px;font-size:14px}.seg .on{background:var(--fg);color:var(--bg)}
.gp{position:absolute;top:100%;left:0;z-index:5;background:var(--bg);border:1px solid var(--bd);border-radius:10px;padding:10px}#gc{display:grid;grid-template-columns:repeat(4,34px);gap:4px;margin:8px 0}.gc{width:34px;height:26px;padding:0}
.tw{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}table{border-collapse:collapse;width:100%;font-size:13px;white-space:nowrap}
th,td{padding:7px 9px;text-align:right;border-bottom:1px solid var(--bd)}th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:500}tr[onclick]{cursor:pointer}
.up{color:var(--up)}.dn{color:var(--dn)}.grid{display:grid;gap:12px}.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:8px}.ch{display:flex;justify-content:space-between;padding:2px 4px}
.ax{fill:var(--mut);font-size:9px}textarea{width:100%;box-sizing:border-box;height:60px;margin-top:8px}
.md{display:none;position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:9;overflow:auto;padding:env(safe-area-inset-top) 8px env(safe-area-inset-bottom)}
.mb{background:var(--bg);border-radius:12px;margin:12px auto;max-width:760px;padding:10px}.st{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:12px;margin:6px 0}.st div{background:var(--card);border-radius:6px;padding:5px;text-align:center}
</style></head><body><main>
<div class="top"><div><h1>NSE Momentum Screener</h1><div class="mut">Data as of __DATE__</div></div><button id="th" onclick="theme()" title="Light / dark">◐</button></div>
<input id="q" type="search" placeholder="Search symbol, e.g. RAYMOND">
<details open><summary>Filters</summary><div class="ctl">
<label>Min price <b id="vp"></b><input id="mp" type="range" min="0" max="500" step="5" value="20"></label>
<label>Min mkt cap (B INR) <b id="vm"></b><input id="mm" type="range" min="0" max="500" step="5" value="10"></label>
<label>Min avg volume (K) <b id="vv"></b><span class="r2"><select id="vd"><option value="1">1D</option><option value="10">10D</option><option value="20">20D</option><option value="30" selected>30D</option><option value="60">60D</option></select><input id="mv" type="range" min="0" max="2000" step="50" value="100"></span></label>
<label>Min ADR % <b id="va"></b><span class="r2"><select id="ad"><option value="5">5D</option><option value="20" selected>20D</option></select><input id="ma" type="range" min="0" max="10" step=".5" value="3"></span></label>
<label>Within % of 52W high <b id="vf"></b><input id="fh" type="range" min="5" max="100" step="5" value="100"></label>
<label>Min volume spike (x avg) <b id="vs"></b><input id="vsl" type="range" min="0" max="5" step=".5" value="0"></label>
<label>Min 1M perf % <b id="vq"></b><input id="p1m" type="range" min="-50" max="100" step="5" value="-50"></label>
<label>Sort by<select id="so"><option value="p3">Perf 3M%</option><option value="p1">Perf 1M%</option><option value="p6">Perf 6M%</option><option value="fh">Near 52W high</option><option value="vr">Volume spike</option><option value="adr">ADR%</option><option value="ch">Chg%</option><option value="mc">Mkt cap</option></select></label>
<label>SMA stack<span style="font-size:14px;color:var(--fg)"><input id="sk" type="checkbox" checked style="width:auto"> 10&gt;20&gt;50&gt;150&gt;200</span></label>
</div></details>
<div class="seg"><button id="bc" onclick="setV('c')">Charts</button><button id="bl" onclick="setV('l')">List</button>
<button id="gb" onclick="$('gp').hidden=!$('gp').hidden">Grid: Auto</button>
<div class="gp" id="gp" hidden><button onclick="setGrid(1,0)">Auto</button><div id="gc"></div><div class="mut" id="gt"></div></div></div>
<div class="seg"><select id="wl" onchange="cur=this.value;render(1)"></select><button onclick="newWL()">+ List</button><button onclick="delWL()">Delete</button></div>
<div class="seg"><select id="ix" onchange="render(1)"></select><button onclick="resetF()">Reset filters</button></div>
<div class="seg" id="pb"></div><div class="mut" id="cnt" style="margin-bottom:6px"></div>
<div class="tw" id="tw"><table id="tb"></table></div><div id="gr" class="grid"></div>
<button id="more" onclick="shown+=pg();render()" style="margin:12px 0">Show more charts</button>
<details><summary>TradingView list</summary><button onclick="cp()" style="margin-top:8px">Copy list</button><textarea id="tv" readonly></textarea></details>
</main>
<div class="md" id="md" onclick="if(event.target===this)closeM()"><div class="mb"><div id="mh"></div><div class="seg" id="pm"></div><div id="ms"></div><button onclick="closeM()" style="width:100%;margin-top:8px">Close</button></div></div>
<script>
const D=__DATA__,$=id=>document.getElementById(id),RT=document.documentElement,COL=["#f6c744","#ff8a3d","#4aa3ff","#b36bff","#8a8a8a"],PER={"1W":5,"1M":21,"3M":63,"6M":126,"YTD":0,"1Y":999};
let shown=8,R=[],per="YTD",view="c",M=-1,cols=1,rows=0,cur="",WL={},tm;
try{if(localStorage.theme)RT.dataset.theme=localStorage.theme;WL=JSON.parse(localStorage.wl||"{}")}catch(e){}
const f=(v,d=2)=>v==null?"-":v.toFixed(d),cl=v=>v>=0?"up":"dn",sg=v=>(v>=0?"+":"")+f(v),pg=()=>rows?cols*rows:8,sv=()=>{try{localStorage.wl=JSON.stringify(WL)}catch(e){}};
const avgV=(x,n)=>{const a=x.d.slice(-n);return a.reduce((s,q)=>s+q[4],0)/a.length},adrN=(x,n)=>{const a=x.d.slice(-n);return(a.reduce((s,q)=>s+q[1]/q[2],0)/a.length-1)*100};
const kv=v=>v>=1e6?f(v/1e6)+"M":f(v/1e3,0)+"K";
function theme(){const d=RT.dataset.theme?RT.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches,n=d?"light":"dark";RT.dataset.theme=n;try{localStorage.theme=n}catch(e){}}
function nDays(){if(per==="YTD"){const y=D.dates[D.dates.length-1].slice(0,4);return D.dates.filter(d=>d.slice(0,4)===y).length}return Math.min(PER[per],D.dates.length)}
function chart(x,i,W,T){const Rr=W<200?28:44,PW=W-Rr,N=Math.max(2,nDays()),a=D.dates.length-N,sl=x.d.slice(a),dt=D.dates.slice(a),bw=PW/N,vh0=T*.17,PH=T-vh0-20,vb=T-14;
 const s50=x.m[2].slice(a).filter(v=>v!=null),lo=Math.min(...sl.map(q=>q[2]),...s50),hi=Math.max(...sl.map(q=>q[1])),vm=Math.max(...sl.map(q=>q[4]))||1,Y=v=>6+(hi-v)/((hi-lo)||1)*(PH-8);let g="";
 sl.forEach((q,j)=>{const cx=(j+.5)*bw,c=q[3]>=q[0]?"var(--up)":"var(--dn)",vh=q[4]/vm*vh0;
  g+=`<line x1="${cx}" x2="${cx}" y1="${Y(q[1])}" y2="${Y(q[2])}" stroke="${c}"/><rect x="${cx-bw*.35}" y="${Y(Math.max(q[0],q[3]))}" width="${bw*.7}" height="${Math.max(1,Math.abs(Y(q[0])-Y(q[3])))}" fill="${c}"/><rect x="${cx-bw*.35}" y="${vb-vh}" width="${bw*.7}" height="${vh}" fill="${c}" opacity=".5"/>`});
 x.m.forEach((m,j)=>{const p=m.slice(a).map((v,q)=>v==null?"":`${(q+.5)*bw},${Y(v)}`).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="${COL[j]}" stroke-width="1.2" clip-path="url(#c${i}t${T})"/>`});
 for(let t=0;t<5;t++){const v=lo+(hi-lo)*t/4;g+=`<text x="${PW+3}" y="${Y(v)+3}" class="ax">${f(v,v<100?1:0)}</text>`}
 if(N<=30){const st=Math.ceil(N/5);dt.forEach((d,j)=>{if(j%st===0)g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(8)}/${d.slice(5,7)}</text>`})}
 else{let last="";dt.forEach((d,j)=>{const m=d.slice(0,7);if(m!==last){last=m;if(j>2)g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(5,7)}/${d.slice(2,4)}</text>`}})}
 const y=Y(x.c);return `<svg viewBox="0 0 ${W} ${T}" width="100%"><clipPath id="c${i}t${T}"><rect width="${PW}" height="${PH}"/></clipPath>${g}<rect x="${PW+2}" y="${y-7}" width="${Rr-3}" height="14" rx="2" fill="${x.ch>=0?"var(--up)":"var(--dn)"}"/><text x="${PW+2+(Rr-3)/2}" y="${y+3}" text-anchor="middle" fill="#fff" font-size="9">${f(x.c,x.c<100?1:0)}</text></svg>`}
const star=s=>`<span onclick="event.stopPropagation();tw('${s}')" style="font-size:19px;cursor:pointer">${cur&&WL[cur]&&WL[cur].includes(s)?"★":"☆"}</span>`;
const card=(x,i,W,T)=>`<div class="card" onclick="openM(${i})"><div class="ch"><span>${star(x.s)} <b>${x.s}</b></span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>${cols>2?"":`<div class="mut" style="padding:0 4px">${f(x.fh,1)}% from 52W high · vol ${f(x.vr,1)}x</div>`}${chart(x,i,W,T)}</div>`;
function seg(){const h=Object.keys(PER).map(k=>`<button class="${k===per?"on":""}" onclick="setP('${k}')">${k}</button>`).join("");$("pb").innerHTML=h;$("pm").innerHTML=h;$("bc").className=view==="c"?"on":"";$("bl").className=view==="l"?"on":""}
function gridUI(){let h="";for(let r=0;r<4;r++)for(let c=0;c<4;c++)h+=`<button class="gc ${rows&&c<cols&&r<rows?"on":""}" onclick="setGrid(${c+1},${r+1})"></button>`;$("gc").innerHTML=h;$("gt").textContent=rows?`${cols} × ${rows} per screen`:"Auto (1 column)";$("gb").textContent="Grid: "+(rows?cols+"×"+rows:"Auto")}
function setGrid(c,r){cols=c;rows=r;gridUI();render(1)}
function wlUI(){$("wl").innerHTML='<option value="">All stocks</option>'+Object.keys(WL).map(n=>`<option value="${n}" ${n===cur?"selected":""}>${n} (${WL[n].length})</option>`).join("")}
function newWL(){const n=(prompt("Watchlist name?")||"").replace(/["'<>]/g,"").trim();if(!n)return;WL[n]=WL[n]||[];cur=n;sv();wlUI();render(1)}
function delWL(){if(cur&&confirm("Delete "+cur+"?")){delete WL[cur];cur="";sv();wlUI();render(1)}}
function tw(s){if(!cur){newWL();if(!cur)return}const l=WL[cur],i=l.indexOf(s);i<0?l.push(s):l.splice(i,1);sv();wlUI();render();if(M>=0)openM(M)}
function ixUI(){$("ix").innerHTML='<option value="">All indices</option>'+Object.keys(D.idx).map(n=>`<option value="${n}">${n} (${D.idx[n].length})</option>`).join("")}
function resetF(){["mp","mm","mv","ma","p1m","vsl"].forEach(i=>$(i).value=$(i).min);$("fh").value=100;$("p1m").value=-50;$("sk").checked=false;$("q").value="";render(1)}
function setP(p){per=p;seg();render();if(M>=0)openM(M)}
function setV(v){view=v;seg();render(1)}
function openM(i){M=i;const x=R[i];$("mh").innerHTML=`<div class="ch"><span>${star(x.s)} <b style="font-size:17px">${x.s}</b></span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>`;
 $("ms").innerHTML=`<div class="st"><div>ADR<br><b>${f(x.adr)}%</b></div><div>Avg vol<br><b>${kv(x.av)}</b></div><div>Mkt cap<br><b>${f(x.mc,1)}B</b></div><div>Vol spike<br><b>${f(x.vr,1)}x</b></div><div>1M<br><b class="${cl(x.p1)}">${f(x.p1,1)}%</b></div><div>3M<br><b class="${cl(x.p3)}">${f(x.p3,1)}%</b></div><div>6M<br><b class="${cl(x.p6)}">${f(x.p6,1)}%</b></div><div>52W high<br><b>${f(x.fh,1)}%</b></div></div>`+chart(x,"m",Math.min(innerWidth-40,720),440);
 $("md").style.display="block";document.body.style.overflow="hidden"}
function closeM(){M=-1;$("md").style.display="none";document.body.style.overflow=""}
function render(reset){if(reset)shown=pg();
 const g=id=>+$(id).value,mp=g("mp"),mv=g("mv"),ma=g("ma"),mm=g("mm"),fh=g("fh"),vs=g("vsl"),pm=g("p1m"),vd=g("vd"),ad=g("ad"),k=$("so").value,q=$("q").value.trim().toUpperCase(),sk=$("sk").checked,ix=$("ix").value;
 $("vp").textContent=mp;$("vv").textContent=mv;$("va").textContent=ma;$("vm").textContent=mm;$("vf").textContent=fh>=100?"off":fh;$("vs").textContent=vs?vs+"x":"off";$("vq").textContent=pm<=-50?"off":pm;
 D.rows.forEach(x=>{x.av=avgV(x,vd);x.adr=adrN(x,ad)});
 R=D.rows.filter(x=>x.c>mp&&x.av>mv*1000&&x.adr>ma&&(x.mc==null||x.mc>=mm)&&(fh>=100||-x.fh<=fh)&&(x.vr||0)>=vs&&(pm<=-50||(x.p1!=null&&x.p1>=pm))&&(!sk||x.st)&&(!q||x.s.includes(q))&&(!cur||(WL[cur]||[]).includes(x.s))&&(!ix||(D.idx[ix]||[]).includes(x.s))).sort((a,b)=>(b[k]??-1e9)-(a[k]??-1e9));
 $("cnt").textContent=R.length+" stocks match";
 $("tw").style.display=view==="l"?"":"none";$("gr").style.display=view==="c"?"grid":"none";$("more").style.display=view==="c"&&R.length>shown?"":"none";
 $("tb").innerHTML=view==="l"?"<tr><th>Symbol</th><th>Close</th><th>Chg%</th><th>ADR%</th><th>AvgVol</th><th>Vol x</th><th>52W hi%</th><th>1M%</th><th>3M%</th><th>6M%</th><th>MktCap(B)</th></tr>"+R.map((x,i)=>`<tr onclick="openM(${i})"><td>${star(x.s)} <b>${x.s}</b></td><td>${f(x.c)}</td><td class="${cl(x.ch)}">${f(x.ch)}</td><td>${f(x.adr)}</td><td>${kv(x.av)}</td><td>${f(x.vr,1)}</td><td>${f(x.fh,1)}</td><td class="${cl(x.p1)}">${f(x.p1,1)}</td><td class="${cl(x.p3)}">${f(x.p3,1)}</td><td class="${cl(x.p6)}">${f(x.p6,1)}</td><td>${f(x.mc,1)}</td></tr>`).join(""):"";
 if(view==="c"){const gr=$("gr");gr.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;const W=Math.max(100,Math.floor(((gr.clientWidth||340)-12*(cols-1))/cols)-18),T=rows?Math.max(150,Math.floor((innerHeight-150)/rows)-60):240;
  gr.innerHTML=R.slice(0,shown).map((x,i)=>card(x,i,W,T)).join("")}else $("gr").innerHTML="";
 $("tv").value=R.map(x=>"NSE:"+x.s.replace(/[&-]/g,"_")).join(",")}
function cp(){const t=$("tv");t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand("copy")}}
["mp","mv","ma","mm","fh","vsl","p1m","q"].forEach(i=>$(i).oninput=()=>render(1));["so","sk","vd","ad"].forEach(i=>$(i).onchange=()=>render(1));
addEventListener("resize",()=>{clearTimeout(tm);tm=setTimeout(()=>render(),200)});
seg();gridUI();wlUI();ixUI();render(1);
</script></body></html>"""


INDEX_FILES = {
    "Nifty 50": ["ind_nifty50list.csv"],
    "Bank Nifty": ["ind_niftybanklist.csv"],
    "Nifty Financial Services": ["ind_niftyfinancelist.csv"],
    "Nifty Auto": ["ind_niftyautolist.csv"],
    "Nifty Pharma": ["ind_niftypharmalist.csv"],
    "Nifty PSU Bank": ["ind_niftypsubanklist.csv"],
    "Nifty IT": ["ind_niftyitlist.csv"],
    "Nifty Metal": ["ind_niftymetallist.csv"],
    "Nifty FMCG": ["ind_niftyfmcglist.csv"],
    "Nifty Realty": ["ind_niftyrealtylist.csv"],
    "Nifty Private Bank": ["ind_nifty_privatebanklist.csv", "ind_niftyprivatebanklist.csv"],
    "Nifty Oil & Gas": ["ind_niftyoilgaslist.csv"],
    "Nifty Healthcare": ["ind_niftyhealthcarelist.csv"],
    "Nifty Energy": ["ind_niftyenergylist.csv"],
    "Nifty IPO": ["ind_niftyipolist.csv", "ind_nifty_ipolist.csv"],
}
INDEX_BASES = ["https://www.niftyindices.com/IndexConstituent/",
               "https://archives.nseindia.com/content/indices/",
               "https://nsearchives.nseindia.com/content/indices/"]


def get_indices(log=print):
    """Index constituents (symbols). Downloaded fresh each run; falls back to the last saved copy."""
    import io
    import requests
    scanner.DATA_DIR.mkdir(exist_ok=True)
    cache_file = scanner.DATA_DIR / "indices.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    out = {}
    for name, files in INDEX_FILES.items():
        syms = None
        for fn in files:
            for base in INDEX_BASES:
                try:
                    rr = requests.get(base + fn, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
                    rr.raise_for_status()
                    df = pd.read_csv(io.StringIO(rr.text))
                    df.columns = [c.strip() for c in df.columns]
                    syms = df["Symbol"].astype(str).str.strip().tolist()
                    break
                except Exception:
                    continue
            if syms:
                break
        if syms:
            out[name] = syms
        elif name in cache:
            out[name] = cache[name]
            log(f"  {name}: download failed, using the last saved list")
        else:
            log(f"  {name}: could not download, skipped")
    cache_file.write_text(json.dumps(out))
    log(f"Index lists ready: {len(out)} of {len(INDEX_FILES)}")
    return out


def r(v, d=2):
    return None if pd.isna(v) else round(float(v), d)


def build_page(path="screener.html", log=print):
    prices = scanner.load_prices()
    m = scanner.compute_all(prices)
    # loose set: Close > SMA50 > SMA150 > SMA200 (the "full stack" box in the page narrows it further)
    idx = get_indices(log)
    idx_syms = {x for lst in idx.values() for x in lst}
    loose = m[(m["Close"] > 10) & (m["AvgVol30"] > 50_000) & (m["ADR%"] > 2.0)
              & (m["Close"] > m["SMA50"]) & (m["SMA50"] > m["SMA150"]) & (m["SMA150"] > m["SMA200"])
              | m["Symbol"].isin(idx_syms)]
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
    present = {x["s"] for x in rows}
    idx_out = {n: [x for x in lst if x in present] for n, lst in idx.items()}
    idx_out = {n: lst for n, lst in idx_out.items() if lst}
    html = TEMPLATE.replace("__DATE__", prices["Date"].max().strftime("%d %b %Y")).replace(
        "__DATA__", json.dumps({"dates": dates, "rows": rows, "idx": idx_out}, separators=(",", ":")))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    log(f"Saved {path} ({len(html) / 1e6:.1f} MB, {len(rows)} stocks)")
    return path
