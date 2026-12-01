"""Builds the Screener site: site/index.html plus the PWA files (manifest, service worker, icons).
Everything (filters, saved screens, lists, flags, charts) runs inside the page."""
import io
import json
import struct
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import scanner

VIEW = 252  # candles stored per stock (about one year)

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
}
INDEX_BASES = ["https://www.niftyindices.com/IndexConstituent/",
               "https://archives.nseindia.com/content/indices/",
               "https://nsearchives.nseindia.com/content/indices/"]

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#000000">
<meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon-192.png">
<title>Screener</title>
<style>
:root{--bg:#fff;--card:#f2f2f2;--fg:#000;--mut:#666;--bd:#d9d9d9;--up:#0a9d74;--dn:#e5322d;color-scheme:light}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#000;--card:#111;--fg:#fff;--mut:#9a9a9a;--bd:#2a2a2a;--up:#26c99a;--dn:#ff5a52;color-scheme:dark}}
:root[data-theme=dark]{--bg:#000;--card:#111;--fg:#fff;--mut:#9a9a9a;--bd:#2a2a2a;--up:#26c99a;--dn:#ff5a52;color-scheme:dark}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:13px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overflow:hidden}
main{display:flex;flex-direction:column;height:100vh;height:100dvh;max-width:1400px;margin:0 auto;width:100%;box-sizing:border-box;padding:0 6px}
#top{flex:0 0 auto;position:relative;z-index:6;background:var(--bg);padding:6px 0;padding-top:max(6px,env(safe-area-inset-top));border-bottom:1px solid var(--bd)}
#res{flex:1 1 auto;min-height:0;overflow-y:auto;overscroll-behavior:contain;-webkit-overflow-scrolling:touch;padding:8px 0 calc(24px + env(safe-area-inset-bottom))}
h1{font-size:17px;margin:0 0 1px}.mut{color:var(--mut);font-size:11px}
.hd{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
input,select,button,textarea{font-size:14px;background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:6px 8px;font-family:inherit}
button{cursor:pointer}
.bar,.bar2,.bar3{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px}
.tg{min-height:34px;padding:6px 11px;font-weight:500}
.tg.on,.seg .on{background:var(--fg);color:var(--bg)}
.ibtn{min-height:34px;padding:6px 10px;display:inline-flex;align-items:center;justify-content:center}
.gwrap,.scrwrap{position:relative}
.gp{position:absolute;top:calc(100% + 6px);left:0;z-index:31;background:var(--bg);border:1px solid var(--bd);border-radius:10px;padding:10px;box-shadow:0 8px 24px rgba(0,0,0,.35)}
#gc{display:grid;grid-template-columns:repeat(4,30px);gap:4px;margin:8px 0}.gc{width:30px;height:24px;padding:0}.gc.on{background:var(--fg)}
.smenu{position:absolute;top:calc(100% + 6px);left:0;z-index:30;width:min(300px,calc(100vw - 24px));background:var(--bg);border:1px solid var(--bd);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.35);padding:6px 0;max-height:70dvh;overflow-y:auto}
.mi{display:flex;align-items:center;gap:10px;padding:9px 14px;font-size:14px;cursor:pointer}
.mi:hover{background:var(--card)}
.mi .ic{width:18px;text-align:center;color:var(--mut)}
.mi .sw{margin-left:auto}
.sec{font-size:11px;color:var(--mut);letter-spacing:.05em;padding:10px 14px 4px}
.si{display:flex;justify-content:space-between;align-items:center;padding:8px 14px;font-size:14px;cursor:pointer;margin:0 6px;border-radius:8px}
.si.on{background:var(--fg);color:var(--bg)}
.star{font-size:16px;padding:0 4px}
.sw{width:34px;height:20px;border-radius:99px;background:var(--bd);position:relative;display:inline-block;flex:0 0 34px}
.sw::after{content:"";position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:.15s}
.sw.on{background:var(--up)}.sw.on::after{left:16px}
details{border:1px solid var(--bd);border-radius:10px;padding:6px 10px;margin-top:6px}
summary{cursor:pointer;font-weight:600}
.ctl{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px;margin-top:8px}
.ctl label{display:flex;flex-direction:column;font-size:12px;color:var(--mut);gap:2px}.ctl b{color:var(--fg)}.ctl select{width:100%}
.r2{display:flex;gap:6px;align-items:center}.r2 select{padding:4px;width:auto}.r2 input{flex:1;min-width:0;padding:0}
.sma{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center;margin-top:8px;font-size:12px}.sma label{display:flex;gap:4px;align-items:center}.sma input{width:auto}
.seg{display:flex;gap:5px;flex-wrap:wrap}.seg button{padding:5px 10px;font-size:13px;min-height:32px}
.tw{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}
th,td{padding:6px 8px;text-align:right;border-bottom:1px solid var(--bd)}th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:500}tr[onclick]{cursor:pointer}
.up{color:var(--up)}.dn{color:var(--dn)}
.grid{display:grid;gap:10px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:6px;cursor:pointer}
.ch{display:flex;justify-content:space-between;align-items:center;padding:0 3px;gap:6px}
.sub{font-size:11px;color:var(--mut);padding:1px 3px 0}.sub b{color:var(--fg)}
.adr{font-size:11px;color:var(--mut);margin-left:6px}.adr b{color:var(--fg)}
.ax{fill:var(--mut);font-size:9px}
textarea{width:100%;box-sizing:border-box;height:60px;margin-top:8px}
.md{display:none;position:fixed;inset:0;background:rgba(0,0,0,.65);z-index:9;overflow:auto;padding:env(safe-area-inset-top) 8px env(safe-area-inset-bottom)}
.mb{background:var(--bg);border-radius:12px;margin:12px auto;max-width:760px;padding:10px}
.st{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:12px;margin:6px 0}.st div{background:var(--card);border-radius:6px;padding:5px;text-align:center}
.fb{width:100%;text-align:left;padding:12px;font-size:15px}
</style></head><body><main>
<div id="top">
 <div class="hd"><div><h1>Screener</h1><div class="mut">NSE momentum · data as of __DATE__</div></div><button id="th" class="tg" onclick="theme()">◐ Theme</button></div>
 <div class="bar">
  <button id="vt" class="tg" onclick="toggleView()">▦ Charts</button>
  <div class="gwrap"><button id="gb" class="ibtn" title="Grid" onclick="$('gp').hidden=!$('gp').hidden"></button>
   <div class="gp" id="gp" hidden><button class="tg" onclick="setGrid(1,0)">Auto (full size)</button><div id="gc"></div><div class="mut" id="gt"></div></div>
  </div>
  <div class="scrwrap">
   <button id="scb" class="tg" onclick="toggleScrMenu(event)">Untitled screen ▾</button>
   <div class="smenu" id="smenu" hidden>
    <div class="mi" onclick="scrAct('save')"><span class="ic">☁</span>Save screen</div>
    <div class="mi" onclick="scrAct('auto')"><span class="ic">⟳</span>Autosave<span class="sw" id="tgas"></span></div>
    <div class="mi" onclick="scrAct('copy')"><span class="ic">⧉</span>Make a copy…</div>
    <div class="mi" onclick="scrAct('rename')"><span class="ic">✎</span>Rename…</div>
    <div class="mi" onclick="dlCsv()"><span class="ic">⤓</span>Download results as CSV</div>
    <div class="mi" onclick="scrAct('new')"><span class="ic">+</span>Create new screen…</div>
    <div class="mi" onclick="scrAct('delete')"><span class="ic">🗑</span>Delete screen</div>
    <div class="sec">RECENTLY USED</div>
    <div id="sList"></div>
   </div>
  </div>
 </div>
 <details id="fl"><summary>Filters</summary><div class="ctl">
  <label>Min price <b id="vp"></b><input id="mp" type="range" min="0" max="500" step="5" value="20"></label>
  <label>Min mkt cap (B INR) <b id="vm"></b><input id="mm" type="range" min="0" max="500" step="5" value="10"></label>
  <label>Min avg volume (K) <b id="vv"></b><span class="r2"><select id="vd"><option value="1">1D</option><option value="10">10D</option><option value="20">20D</option><option value="30" selected>30D</option><option value="60">60D</option></select><input id="mv" type="range" min="0" max="2000" step="50" value="100"></span></label>
  <label>Min ADR % <b id="va"></b><span class="r2"><select id="ad"><option value="5">5D</option><option value="20" selected>20D</option></select><input id="ma" type="range" min="0" max="10" step=".5" value="3"></span></label>
  <label>Within % of 52W high <b id="vf"></b><input id="fh" type="range" min="5" max="100" step="5" value="100"></label>
  <label>Min volume spike (x avg) <b id="vs"></b><input id="vsl" type="range" min="0" max="5" step=".5" value="0"></label>
  <label>Min RS rating (1-99) <b id="vr"></b><input id="rs" type="range" min="0" max="99" step="1" value="0"></label>
  <label>Min 1M perf<select id="p1"></select></label>
  <label>Min 3M perf<select id="p3"></select></label>
  <label>Min 6M perf<select id="p6"></select></label>
  <label>Min 12M perf<select id="p12"></select></label>
  <label>Sort by<select id="so"><option value="p3">Perf 3M%</option><option value="p1">Perf 1M%</option><option value="p6">Perf 6M%</option><option value="p12">Perf 12M%</option><option value="rs">RS rating</option><option value="fh">Near 52W high</option><option value="vr">Volume spike</option><option value="adr">ADR%</option><option value="ch">Chg%</option><option value="bvk">Breakout volume</option><option value="tdk">Closest to trendline</option><option value="mc">Mkt cap</option></select></label>
 </div>
 <div class="sma"><b>SMA stack:</b>
  <label><input type="checkbox" id="k0" checked>Close &gt; SMA10</label>
  <label><input type="checkbox" id="k1" checked>SMA10 &gt; SMA20</label>
  <label><input type="checkbox" id="k2" checked>SMA20 &gt; SMA50</label>
  <label><input type="checkbox" id="k3" checked>SMA50 &gt; SMA150</label>
  <label><input type="checkbox" id="k4" checked>SMA150 &gt; SMA200</label>
 </div>
 <div class="sma"><b>Trendline breakout:</b>
  <label><input type="checkbox" id="tlo">Only setups</label>
  <label>stage <select id="tlst"><option value="any">any</option><option value="pre">approaching</option><option value="brk">breakout</option></select></label>
  <label>breakout <select id="tld"><option value="99">within 5d</option><option value="3">within 3d</option><option value="1">today/yest.</option><option value="0">today</option></select></label>
  <label>max below line <b id="vdi"></b><input id="tldist" type="range" min="0" max="20" step=".5" value="20" style="width:90px"></label>
  <label>max vol dry-up <b id="vdr"></b><input id="tldry" type="range" min="0" max="3" step=".1" value="3" style="width:90px"></label>
  <label>min touches <select id="tlt"><option value="3">3</option><option value="4">4</option><option value="5">5</option></select></label>
  <label>min vol <b id="vtv"></b><input id="tlv" type="range" min="0" max="4" step=".1" value="0" style="width:90px"></label>
  <label>max depth <b id="vtp"></b><input id="tlp" type="range" min="10" max="100" step="5" value="100" style="width:90px"></label>
  <label><input type="checkbox" id="tlu">Uptrend (SMA50 &gt; SMA200)</label>
 </div>
 <div class="sma"><b>Candle:</b>
  <label><select id="cpt"><option value="any">any</option><option value="bull">hammer / bullish pin</option><option value="bear">shooting star / bearish pin</option></select></label>
  <label>within <select id="cpd"><option value="0">today</option><option value="1">2 days</option><option value="2">3 days</option></select></label>
  <label>min wick <b id="vcw"></b><input id="cpw" type="range" min="30" max="80" step="5" value="30" style="width:90px"></label>
  <label><input type="checkbox" id="cpn">at SMA10/20/50</label>
  <label><input type="checkbox" id="cpu">uptrend</label>
 </div></details>
 <div class="bar2">
  <select id="wl" onchange="cur=this.value;render()"></select>
  <button class="tg" onclick="newWL()">+ List</button>
  <button class="tg" onclick="delWL()">Delete list</button>
  <select id="ff" onchange="chg()"></select>
  <select id="ix" onchange="chg()"></select>
  <button class="tg" onclick="resetBtn()">Reset filters</button>
 </div>
 <div class="bar3"><div class="seg" id="pb"></div><span class="mut" id="cnt"></span></div>
</div>
<div id="res">
 <div class="tw" id="twrap" style="display:none"><table id="tb"></table></div>
 <div id="gr" class="grid"></div>
 <details><summary>TradingView list</summary><button onclick="cp()" style="margin-top:8px">Copy list</button><textarea id="tv" readonly></textarea></details>
</div>
</main>
<div class="md" id="md" onclick="if(event.target===this)closeM()"><div class="mb"><div id="mh"></div><div class="seg" id="pm"></div><div id="ms"></div><button onclick="closeM()" style="width:100%;margin-top:8px">Close</button></div></div>
<div class="md" id="fs" onclick="if(event.target===this)fsClose()"><div class="mb"><div id="fsh" style="font-size:16px;margin-bottom:8px"></div><div id="fsb" style="display:grid;gap:6px"></div><button onclick="fsClose()" style="width:100%;margin-top:10px">Close</button></div></div>
<script>
const D=__DATA__,$=id=>document.getElementById(id),RT=document.documentElement,COL=["#f6c744","#ff8a3d","#4aa3ff","#b36bff","#8a8a8a"],PER={"1W":5,"1M":21,"3M":63,"6M":126,"YTD":0,"1Y":999},PO='<option value="0">off</option><option value="10">10%</option><option value="20">20%</option><option value="30">30%</option><option value="50">50%</option><option value="100">100%</option>',PRE="NSE indices (all)";
const GI='<svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="5.5" height="5.5" rx="1"/><rect x="10.5" y="2" width="5.5" height="5.5" rx="1"/><rect x="2" y="10.5" width="5.5" height="5.5" rx="1"/><rect x="10.5" y="10.5" width="5.5" height="5.5" rx="1"/></svg>';
const FC=["#ff5a52","#ff9f40","#26c99a","#4aa3ff","#b36bff"],FN=["Red","Orange","Green","Blue","Purple"],FE=["🔴","🟠","🟢","🔵","🟣"];
const NUM=["mp","mm","mv","vd","ma","ad","fh","vsl","rs","p1","p3","p6","p12","so","tld","tlt","tlv","tlp","tlo","tlu","tlst","tldist","tldry","cpt","cpd","cpw","cpn","cpu"],KS=[0,1,2,3,4],DEF={mp:"20",mm:"10",mv:"100",vd:"30",ma:"3",ad:"20",fh:"100",vsl:"0",rs:"0",p1:"0",p3:"0",p6:"0",p12:"0",so:"p3",ix:"",ff:"",tld:"99",tlt:"3",tlv:"0",tlp:"100",tlo:false,tlu:false,tlst:"any",tldist:"20",tldry:"3",cpt:"any",cpd:"2",cpw:"30",cpn:false,cpu:false,k0:true,k1:true,k2:true,k3:true,k4:true};
let per="YTD",view="c",M=-1,cols=1,rows=4,cur="",WL={},SC={},FLG={},AS=false,CS="",tm,R=[],FS="",cardN=0,LW=300,LT=240,rafId=0,svT=0,cvd=null,cad=null;
const CB=12;  // charts drawn per batch; more are added as you scroll
try{if(localStorage.theme)RT.dataset.theme=localStorage.theme;WL=JSON.parse(localStorage.wl||"{}");SC=JSON.parse(localStorage.scr||"{}");FLG=JSON.parse(localStorage.fl||"{}");AS=localStorage.as==="1";CS=localStorage.cs||"";const gg=JSON.parse(localStorage.grid||'{"c":1,"r":4}');cols=gg.c;rows=gg.r}catch(e){}
for(const k in SC)if(!SC[k].v)SC[k]={v:SC[k],fav:false,last:0};
WL[PRE]=D.idxAll||[];
const f=(v,d=2)=>v==null?"-":v.toFixed(d),cl=v=>v!=null&&v<0?"dn":"up",sg=v=>(v>=0?"+":"")+f(v),kv=v=>v>=1e6?f(v/1e6)+"M":f(v/1e3,0)+"K";
const avgV=(x,n)=>{const a=x.d.slice(-n);return a.reduce((s,q)=>s+q[4],0)/a.length},adrN=(x,n)=>{const a=x.d.slice(-n);return(a.reduce((s,q)=>s+q[1]/q[2],0)/a.length-1)*100};
const setC=(id,v)=>{const el=$(id);if(v===undefined)return;if(el.type==="checkbox")el.checked=!!v;else el.value=v};
const clean=s=>(s||"").replace(/["'<>\\]/g,"").trim();
const sv=()=>{try{localStorage.wl=JSON.stringify(WL);localStorage.scr=JSON.stringify(SC);localStorage.fl=JSON.stringify(FLG);localStorage.as=AS?"1":"0";localStorage.cs=CS;localStorage.grid=JSON.stringify({c:cols,r:rows})}catch(e){}};
function theme(){const d=RT.dataset.theme?RT.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches,n=d?"light":"dark";RT.dataset.theme=n;try{localStorage.theme=n}catch(e){}}
function nDays(){if(per==="YTD"){const y=D.dates[D.dates.length-1].slice(0,4);return D.dates.filter(d=>d.slice(0,4)===y).length}return Math.min(PER[per],D.dates.length)}
function chart(x,i,W,T){const Rr=W<200?28:44,PW=W-Rr,N=Math.max(2,nDays()),a=D.dates.length-N,sl=x.d.slice(a),dt=D.dates.slice(a),bw=PW/N,vh0=T*.17,PH=T-vh0-20,vb=T-14;
 const tlPts=x.tl?[x.tl.ya,x.tl.e]:[],allS=x.m.flatMap(m=>m.slice(a)).filter(v=>v!=null),lo=Math.min(...sl.map(q=>q[2]),...allS,...tlPts),hi=Math.max(...sl.map(q=>q[1]),...tlPts),vm=Math.max(...sl.map(q=>q[4]))||1,Y=v=>6+(hi-v)/((hi-lo)||1)*(PH-8);let g="";
 sl.forEach((q,j)=>{const cx=(j+.5)*bw,c=q[3]>=q[0]?"var(--up)":"var(--dn)",vh=q[4]/vm*vh0;
  g+=`<line x1="${cx}" x2="${cx}" y1="${Y(q[1])}" y2="${Y(q[2])}" stroke="${c}"/><rect x="${cx-bw*.35}" y="${Y(Math.max(q[0],q[3]))}" width="${bw*.7}" height="${Math.max(1,Math.abs(Y(q[0])-Y(q[3])))}" fill="${c}"/><rect x="${cx-bw*.35}" y="${vb-vh}" width="${bw*.7}" height="${vh}" fill="${c}" opacity=".5"/>`});
 x.m.forEach((m,j)=>{const p=m.slice(a).map((v,q)=>v==null?"":`${(q+.5)*bw},${Y(v)}`).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="${COL[j]}" stroke-width="1.2" clip-path="url(#c${i}t${T})"/>`});
 if(x.tl){const A0=x.tl.a,A1=D.dates.length-1,pts=[];for(let A=Math.max(A0,a);A<=A1;A++){const v=x.tl.ya+(x.tl.e-x.tl.ya)*(A-A0)/((A1-A0)||1);pts.push(`${(A-a+.5)*bw},${Y(v)}`)}g+=`<polyline points="${pts.join(" ")}" fill="none" stroke="var(--fg)" stroke-width="1.4"${x.tl.st==="pre"?' stroke-dasharray="4 3"':""} clip-path="url(#c${i}t${T})"/>`}
 if(x.cp){const jj=D.dates.length-1-x.cp.age-a;if(jj>=0&&jj<N){const cx=(jj+.5)*bw;g+=`<rect x="${cx-bw*.6}" y="1" width="${bw*1.2}" height="${PH-2}" fill="none" stroke="#f6c744" stroke-width="1" stroke-dasharray="2 2"/>`}}
 for(let t=0;t<5;t++){const v=lo+(hi-lo)*t/4;g+=`<text x="${PW+3}" y="${Y(v)+3}" class="ax">${f(v,v<100?1:0)}</text>`}
 if(N<=30){const st=Math.ceil(N/5);dt.forEach((d,j)=>{if(j%st===0)g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(8)}/${d.slice(5,7)}</text>`})}
 else{let last="";dt.forEach((d,j)=>{const m=d.slice(0,7);if(m!==last){last=m;if(j>2)g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(5,7)}/${d.slice(2,4)}</text>`}})}
 const y=Y(x.c);return `<svg width="${W}" height="${T}" viewBox="0 0 ${W} ${T}"><clipPath id="c${i}t${T}"><rect width="${PW}" height="${PH}"/></clipPath>${g}<rect x="${PW+2}" y="${y-7}" width="${Rr-3}" height="14" rx="2" fill="${x.ch>=0?"var(--up)":"var(--dn)"}"/><text x="${PW+2+(Rr-3)/2}" y="${y+3}" text-anchor="middle" fill="#fff" font-size="9">${f(x.c,x.c<100?1:0)}</text></svg>`}
const inCur=s=>!!(cur&&WL[cur]&&WL[cur].includes(s));
const flagOf=s=>cur&&FLG[cur]?FLG[cur][s]:undefined;
const flag=(col,fill,dim)=>`<svg width="14" height="16" viewBox="0 0 14 16" style="vertical-align:-2px;opacity:${dim?.35:1}"><path d="M1.5 1v14" stroke="${col}" stroke-width="1.6" stroke-linecap="round"/><path d="M1.5 1.5h10.5l-2.6 3.3 2.6 3.2H1.5z" fill="${fill?col:"none"}" stroke="${col}" stroke-width="1.2" stroke-linejoin="round"/></svg>`;
const star=s=>{const c=flagOf(s),inL=inCur(s);return `<span onclick="event.stopPropagation();fsOpen('${s}')" title="Flag" style="cursor:pointer;display:inline-flex;vertical-align:middle">${flag(c!=null?FC[c]:"#888",c!=null,!inL&&c==null)}</span>`};
const tlTag=x=>!x.tl?"":x.tl.st==="pre"?`<span class="adr">▼ TL · <b>${f(x.tl.dist,1)}% below</b> · dry-up <b>${f(x.tl.dry,1)}x</b></span>`:`<span class="adr">▲ TL · <b>${x.tl.bd?x.tl.bd+"d ago":"today"}</b> · vol <b>${f(x.tl.bv,1)}x</b></span>`;
const cpTag=x=>x.cp?`<span class="adr">${x.cp.t==="bull"?"🔨 Hammer":"☄ Shooting star"} · ${x.cp.age?x.cp.age+"d ago":"today"}</span>`:"";
const card=(x,i,W,T)=>rows
 ?`<div class="card" onclick="openM(${i})"><div class="ch"><span>${star(x.s)} <b>${x.s}</b><span class="adr">ADR <b>${f(x.a20)}%</b> · RS <b>${x.rs??"-"}</b></span>${tlTag(x)}${cpTag(x)}</span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>${chart(x,i,W,T)}</div>`
 :`<div class="card" onclick="openM(${i})"><div class="ch"><span>${star(x.s)} <b>${x.s}</b></span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div><div class="sub">ADR(20D) <b>${f(x.a20)}%</b> · RS <b>${x.rs??"-"}</b></div>${x.tl?`<div class="sub">${tlTag(x)}</div>`:""}${x.cp?`<div class="sub">${cpTag(x)}</div>`:""}<div class="sub">${f(x.fh,1)}% from 52W high · vol ${f(x.vr,1)}x</div>${chart(x,i,W,T)}</div>`;
function seg(){const h=Object.keys(PER).map(k=>`<button class="${k===per?"on":""}" onclick="setP('${k}')">${k}</button>`).join("");$("pb").innerHTML=h;$("pm").innerHTML=h}
function setP(p){per=p;seg();render();if(M>=0)openM(M)}
function gridUI(){let h="";for(let r=0;r<4;r++)for(let c=0;c<4;c++)h+=`<button class="gc ${rows&&c<cols&&r<rows?"on":""}" onclick="setGrid(${c+1},${r+1})"></button>`;$("gc").innerHTML=h;$("gt").textContent=rows?`${cols} × ${rows} charts per screen`:"Auto: full size";$("gb").innerHTML=GI}
function setGrid(c,r){cols=c;rows=r;$("gp").hidden=true;gridUI();sv();render()}
function toggleView(){view=view==="c"?"l":"c";render()}
function wlUI(){$("wl").innerHTML='<option value="">All stocks</option>'+Object.keys(WL).map(n=>`<option value="${n}" ${n===cur?"selected":""}>${n===PRE?"★ ":""}${n} (${WL[n].length})</option>`).join("")}
function newWL(){const n=clean(prompt("Watchlist ka naam?"));if(!n||n===PRE||n in WL)return;WL[n]=[];FLG[n]={};cur=n;sv();wlUI();render()}
function delWL(){if(!cur||cur===PRE)return;if(confirm("Delete "+cur+"?")){delete WL[cur];delete FLG[cur];cur="";sv();wlUI();render()}}
function fsOpen(s){
 if(!cur){const names=Object.keys(WL).filter(n=>n!==PRE);if(names.length)cur=names[0];else{let k=1;while(("Watchlist "+k) in WL)k++;const n="Watchlist "+k;WL[n]=[];FLG[n]={};cur=n;sv()}wlUI()}
 FS=s;const c=flagOf(s),inL=inCur(s);
 $("fsh").innerHTML=`<b>${s}</b><select id="fsl" onchange="fsList(this.value)" style="width:100%;margin-top:8px;padding:10px">${Object.keys(WL).map(n=>`<option value="${n}" ${n===cur?"selected":""}>${n===PRE?"★ ":""}${n}</option>`).join("")}<option value="__new">+ Nayi list…</option></select>`;
 $("fsb").innerHTML=FE.map((e,i)=>`<button class="fb" onclick="fsSet(${i})">${e} ${FN[i]}${c===i?"  ✓":""}</button>`).join("")+`<button class="fb" onclick="fsSet(-1)">⚪ No flag${inL&&c==null?"  ✓":""}</button>`+(inL&&cur!==PRE?`<button class="fb" onclick="fsSet(-2)">✖ Remove from ${cur}</button>`:"");
 $("fs").style.display="block";document.body.style.overflow="hidden"}
function fsList(v){if(v==="__new"){const n=clean(prompt("Nayi list ka naam?"));if(n&&!(n in WL)){WL[n]=[];FLG[n]={};cur=n;sv()}}else cur=v;wlUI();fsOpen(FS)}
function fsSet(v){const s=FS;if(!cur)return;WL[cur]=WL[cur]||[];FLG[cur]=FLG[cur]||{};
 if(v===-2){WL[cur]=WL[cur].filter(x=>x!==s);delete FLG[cur][s]}
 else{if(!WL[cur].includes(s))WL[cur].push(s);if(v===-1)delete FLG[cur][s];else FLG[cur][s]=v}
 sv();fsClose();wlUI();render();if(M>=0)openM(M)}
function fsClose(){$("fs").style.display="none";document.body.style.overflow=""}
function ffUI(){$("ff").innerHTML='<option value="">All flags</option><option value="none">No flag</option>'+FE.map((e,i)=>`<option value="${i}">${e} ${FN[i]}</option>`).join("")}
function ixUI(){$("ix").innerHTML='<option value="">All indices</option>'+Object.keys(D.idx).map(n=>`<option value="${n}">${n} (${D.idx[n].length})</option>`).join("")}
const snap=()=>{const o={};NUM.forEach(id=>o[id]=$(id).type==="checkbox"?$(id).checked:$(id).value);o.ix=$("ix").value;o.ff=$("ff").value;KS.forEach(i=>o["k"+i]=$("k"+i).checked);return o};
const apply=o=>{NUM.forEach(id=>setC(id,o[id]));setC("ix",o.ix);setC("ff",o.ff);KS.forEach(i=>setC("k"+i,o["k"+i]))};
const smOpen=()=>!$("smenu").hidden;
function scbUI(){$("scb").textContent=(CS||"Untitled screen")+(smOpen()?" ▴":" ▾")}
function toggleScrMenu(e){e.stopPropagation();const m=$("smenu");m.hidden=!m.hidden;if(!m.hidden)scrUI();scbUI()}
function closeMenu(){$("smenu").hidden=true;scbUI()}
function scrUI(){$("tgas").className="sw"+(AS?" on":"");
 const names=Object.keys(SC).sort((a,b)=>(SC[b].fav-SC[a].fav)||(SC[b].last-SC[a].last));
 $("sList").innerHTML=names.map(n=>`<div class="si ${n===CS?"on":""}" onclick="loadScr('${n}')"><span>${n}</span><span class="star" onclick="event.stopPropagation();favScr('${n}')">${SC[n].fav?"★":"☆"}</span></div>`).join("")||'<div class="mut" style="padding:6px 14px">Abhi koi saved screen nahi hai</div>'}
function putScr(n){SC[n]={v:snap(),fav:!!(SC[n]&&SC[n].fav),last:Date.now()};CS=n;sv()}
function scrAct(a){
 if(a==="auto"){AS=!AS;if(AS&&CS)putScr(CS);sv();scrUI();return}
 if(a==="save"){if(CS)putScr(CS);else{const n=clean(prompt("Screen ka naam?"));if(n&&!(n in SC))putScr(n)}}
 else if(a==="copy"){const n=clean(prompt("Copy ka naam?"));if(n&&!(n in SC))putScr(n)}
 else if(a==="rename"){if(!CS)return;const n=clean(prompt("Naya naam?",CS));if(n&&n!==CS&&!(n in SC)){SC[n]=SC[CS];delete SC[CS];CS=n;sv()}}
 else if(a==="new"){const n=clean(prompt("Naye screen ka naam?"));if(!n||n in SC)return;resetF();putScr(n)}
 else if(a==="delete"){if(!CS||!confirm("Delete "+CS+"?"))return;delete SC[CS];CS="";sv()}
 closeMenu();render()}
function loadScr(n){const o=SC[n];if(!o)return;apply(o.v);CS=n;o.last=Date.now();sv();closeMenu();render()}
function favScr(n){SC[n].fav=!SC[n].fav;sv();scrUI()}
function dlCsv(){const h=["Symbol","Close","Chg%","ADR20%","RS","VolX","FromHigh%","1M%","3M%","6M%","12M%","MktCapB"];
 const body=R.map(x=>[x.s,x.c,x.ch,x.a20,x.rs,x.vr,x.fh,x.p1,x.p3,x.p6,x.p12,x.mc].map(v=>v==null?"":v).join(","));
 const blob=new Blob([[h.join(","),...body].join("\n")],{type:"text/csv"}),a=document.createElement("a");
 a.href=URL.createObjectURL(blob);a.download=(CS||"screener")+".csv";document.body.appendChild(a);a.click();a.remove();closeMenu()}
function resetF(){Object.keys(DEF).forEach(id=>setC(id,DEF[id]));render()}
function resetBtn(){resetF();if(AS&&CS){SC[CS].v=snap();sv()}}
function chg(){if(AS&&CS&&SC[CS]){SC[CS].v=snap();saveSoon()}render()}
function later(){if(!rafId)rafId=requestAnimationFrame(()=>{rafId=0;render()})}
function saveSoon(){clearTimeout(svT);svT=setTimeout(sv,400)}
function paintCards(){const gr=$("gr");
 if(view!=="c"){gr.innerHTML="";return}
 const W=Math.max(120,Math.floor(((gr.clientWidth||340)-10*(cols-1))/cols)-14),avail=($("res").clientHeight||560)-16,T=rows?Math.max(80,Math.floor((avail-10*(rows-1))/rows)-(cols>1?40:46)):240;
 gr.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
 LW=W;LT=T;cardN=Math.min(CB,R.length);
 gr.innerHTML=R.slice(0,cardN).map((x,i)=>card(x,i,W,T)).join("")}
function growCards(){if(view!=="c"||cardN>=R.length)return;const from=cardN;cardN=Math.min(R.length,cardN+CB);
 $("gr").insertAdjacentHTML("beforeend",R.slice(from,cardN).map((x,k)=>card(x,from+k,LW,LT)).join(""))}
function openM(i){M=i;const x=R[i];$("mh").innerHTML=`<div class="ch"><span>${star(x.s)} <b style="font-size:17px">${x.s}</b></span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>`;
 $("ms").innerHTML=`<div class="st"><div>ADR 20D<br><b>${f(x.a20)}%</b></div><div>RS<br><b>${x.rs??"-"}</b></div><div>Avg vol<br><b>${kv(x.av)}</b></div><div>Vol spike<br><b>${f(x.vr,1)}x</b></div><div>1M<br><b class="${cl(x.p1)}">${f(x.p1,1)}%</b></div><div>3M<br><b class="${cl(x.p3)}">${f(x.p3,1)}%</b></div><div>6M<br><b class="${cl(x.p6)}">${f(x.p6,1)}%</b></div><div>12M<br><b class="${cl(x.p12)}">${f(x.p12,1)}%</b></div></div><div class="mut">Mkt cap ${f(x.mc,1)}B · 52W high ${f(x.fh,1)}%</div>${x.tl?`<div class="mut">Trendline: ${x.tl.t} touches · ${x.tl.st==="pre"?`approaching, ${f(x.tl.dist,1)}% below line · vol dry-up ${f(x.tl.dry,1)}x`:`breakout ${x.tl.bd?x.tl.bd+" days ago":"today"} · ${f(x.tl.bp,1)}% above line · vol ${f(x.tl.bv,1)}x`} · base depth ${f(x.tl.dp,1)}%</div>`:""}`+chart(x,"m",Math.min(innerWidth-40,720),440);
 $("md").style.display="block";document.body.style.overflow="hidden"}
function closeM(){M=-1;$("md").style.display="none";document.body.style.overflow=""}
const upOK=x=>{const s50=x.m[2][x.m[2].length-1],s200=x.m[4][x.m[4].length-1];return s50!=null&&s200!=null&&x.c>s50&&s50>s200};
function render(){
 const g=id=>+$(id).value,mp=g("mp"),mv=g("mv"),ma=g("ma"),mm=g("mm"),fh=g("fh"),vs=g("vsl"),rsm=g("rs"),vd=g("vd"),ad=g("ad"),k=$("so").value,ix=$("ix").value,ff=$("ff").value,tlo=$("tlo").checked,tlu=$("tlu").checked,tld=+$("tld").value,tlt=+$("tlt").value,tlv=g("tlv"),tlp=g("tlp"),tlst=$("tlst").value,tldist=g("tldist"),tldry=g("tldry"),cpt=$("cpt").value,cpd=+$("cpd").value,cpw=g("cpw"),cpn=$("cpn").checked,cpu=$("cpu").checked,cpAct=cpt!=="any"||cpn||cpu,tlAct=tlo||tlv>0||tlp<100||tld<99||tlt>3||tlst!=="any"||tldist<20||tldry<3,
  tlOK=x=>{const t=x.tl;if(!t)return false;if(tlst!=="any"&&t.st!==tlst)return false;if(t.st==="brk"&&(t.bd>tld||t.bv<tlv))return false;if(t.st==="pre"&&(t.dist>tldist||t.dry>tldry))return false;return t.dp<=tlp&&t.t>=tlt},
  cpOK=x=>{const p=x.cp;if(cpt!=="any"&&(!p||p.t!==cpt||p.age>cpd||p.wk<cpw))return false;if(cpn&&(!p||!p.ns))return false;return !cpu||upOK(x)},
  pr={p1:g("p1"),p3:g("p3"),p6:g("p6"),p12:g("p12")},ks=KS.map(i=>$("k"+i).checked);
 $("vp").textContent=mp;$("vv").textContent=mv;$("va").textContent=ma;$("vm").textContent=mm;$("vf").textContent=fh>=100?"off":fh;$("vs").textContent=vs?vs+"x":"off";$("vr").textContent=rsm||"off";$("vtv").textContent=tlv||"off";$("vtp").textContent=tlp>=100?"off":tlp;$("vdi").textContent=tldist>=20?"off":tldist+"%";$("vdr").textContent=tldry>=3?"off":tldry;$("vcw").textContent=cpw;
 if(cvd!==vd){D.rows.forEach(x=>x.av=avgV(x,vd));cvd=vd}
 if(cad!==ad){D.rows.forEach(x=>x.adr=adrN(x,ad));cad=ad}
 const pOK=x=>["p1","p3","p6","p12"].every(c=>!pr[c]||(x[c]!=null&&x[c]>=pr[c]));
 const stackOK=x=>{const L=x.m.map(a=>a[a.length-1]),P=[[x.c,L[0]],[L[0],L[1]],[L[1],L[2]],[L[2],L[3]],[L[3],L[4]]];return P.every((p,j)=>!ks[j]||(p[0]!=null&&p[1]!=null&&p[0]>p[1]))};
 const curSet=new Set(cur&&WL[cur]?WL[cur]:[]),ixSet=new Set(ix&&D.idx[ix]?D.idx[ix]:[]);
 R=D.rows.filter(x=>x.c>mp&&x.av>mv*1000&&x.adr>ma&&(x.mc==null||x.mc>=mm)&&(fh>=100||(x.fh!=null&&-x.fh<=fh))&&(x.vr||0)>=vs&&(!rsm||(x.rs!=null&&x.rs>=rsm))&&pOK(x)&&stackOK(x)&&(!cur||curSet.has(x.s))&&(!ix||ixSet.has(x.s))&&(!ff||!cur||(ff==="none"?flagOf(x.s)==null:flagOf(x.s)===+ff))&&(!tlAct||tlOK(x))&&(!tlu||upOK(x))&&(!cpAct||cpOK(x))).sort((a,b)=>(b[k]??-1e9)-(a[k]??-1e9));
 $("cnt").textContent=R.length+" stocks match";
 $("vt").textContent=view==="c"?"▦ Charts":"☰ List";
 $("twrap").style.display=view==="l"?"":"none";$("gr").style.display=view==="c"?"grid":"none";
 $("tb").innerHTML=view==="l"?"<tr><th>Symbol</th><th>Close</th><th>Chg%</th><th>ADR%</th><th>AvgVol</th><th>Vol x</th><th>RS</th><th>52W hi%</th><th>1M%</th><th>3M%</th><th>6M%</th><th>12M%</th><th>MktCap(B)</th></tr>"+R.map((x,i)=>`<tr onclick="openM(${i})"><td>${star(x.s)} <b>${x.s}</b></td><td>${f(x.c)}</td><td class="${cl(x.ch)}">${f(x.ch)}</td><td>${f(x.adr)}</td><td>${kv(x.av)}</td><td>${f(x.vr,1)}</td><td>${x.rs??"-"}</td><td>${f(x.fh,1)}</td><td class="${cl(x.p1)}">${f(x.p1,1)}</td><td class="${cl(x.p3)}">${f(x.p3,1)}</td><td class="${cl(x.p6)}">${f(x.p6,1)}</td><td class="${cl(x.p12)}">${f(x.p12,1)}</td><td>${f(x.mc,1)}</td></tr>`).join(""):"";
 paintCards();
 $("tv").value=R.map(x=>"NSE:"+x.s.replace(/[&-]/g,"_")).join(",");
 if(smOpen())scrUI();
 scbUI()}
function cp(){const t=$("tv");t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand("copy")}}
ffUI();ixUI();["p1","p3","p6","p12"].forEach(i=>$(i).innerHTML=PO);
gridUI();wlUI();seg();scbUI();
apply(DEF);
["mp","mm","mv","ma","fh","vsl","rs","tlv","tlp","tldist","tldry"].forEach(i=>{$(i).oninput=later;$(i).onchange=()=>chg()});
["so","vd","ad","p1","p3","p6","p12"].forEach(i=>$(i).onchange=()=>chg());
KS.forEach(i=>$("k"+i).onchange=()=>chg());["tlo","tlu","tld","tlt","tlst"].forEach(i=>$(i).onchange=()=>chg());["cpt","cpd","cpn","cpu"].forEach(i=>$(i).onchange=()=>chg());$("cpw").oninput=later;$("cpw").onchange=()=>chg();
$("fl").ontoggle=()=>render();
document.addEventListener("click",e=>{if(smOpen()&&!(e.target.closest&&e.target.closest(".scrwrap")))closeMenu()});
addEventListener("resize",()=>{clearTimeout(tm);tm=setTimeout(()=>render(),200)});
if(CS&&SC[CS])apply(SC[CS].v);
D.rows.forEach(x=>{x.a20=adrN(x,20);x.bvk=x.tl&&x.tl.st==="brk"?x.tl.bv:null;x.tdk=x.tl&&x.tl.st==="pre"?-x.tl.dist:null});
$("res").onscroll=()=>{const el=$("res");if(el.scrollTop+el.clientHeight>el.scrollHeight-500)growCards()};
addEventListener("pagehide",sv);
render();
if("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js").catch(()=>{});
</script></body></html>"""


def r(v, d=2):
    return None if pd.isna(v) else round(float(v), d)


def get_indices(log=print):
    """Index constituents (symbols). Downloaded fresh each run; falls back to the last saved copy."""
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


def trendline_setup(high, low, close, vol, k=4, back=5, tol=0.01, min_touch=3, min_span=20,
                    max_b_age=80, max_dist=10.0, pre_touch=4):
    """Best falling trendline through 3+ lower highs, in one of two states:
    'brk' = price closed above it within the last `back` bars (breakout)
    'pre' = price is still under it, at most `max_dist` % below (approaching the line).
    Arrays cover the stored one-year window, oldest first. Returns a dict or None."""
    n = len(high)
    if n < 60:
        return None
    piv = np.array([i for i in range(k, n - k) if high[i] == high[i - k:i + k + 1].max()])
    if len(piv) < 2:
        return None
    best, best_key = None, None
    for b in piv[piv >= n - max_b_age]:            # last touch of the line is recent
        for a in piv[piv <= b - min_span]:         # first touch of the line
            if high[a] <= high[b]:
                continue                           # must be a lower high
            slope = (high[b] - high[a]) / (b - a)
            line = high[a] + slope * (np.arange(a, n) - a)
            pv = piv[(piv >= a) & (piv <= b)]      # pivot highs on the segment
            lp = high[a] + slope * (pv - a)
            dev = (high[pv] - lp) / lp
            if (dev > tol).any():
                continue                           # a high pokes through the line
            touches = int((np.abs(dev) <= tol).sum())
            if touches < min_touch:
                continue
            if (close[a + 1:b] > line[1:b - a] * (1 + tol)).any():
                continue                           # closed above the line before the last touch
            post_line = line[b + 1 - a:]
            above = close[b + 1:] > post_line * 1.005
            vlast = vol[-30:].mean()
            if above.any():                        # breakout: first close above the line
                bd = b + 1 + int(np.argmax(above))
                if bd < n - back or close[-1] < post_line[-1] * 0.99:
                    continue                       # too old, or it already faded
                vavg = vol[max(0, bd - 30):bd].mean()
                st = "brk"
                extra = dict(bd=int(n - 1 - bd), bp=round(float((close[bd] / line[bd - a] - 1) * 100), 2),
                             bv=round(float(vol[bd] / vavg), 2) if vavg > 0 else 0.0)
            else:                                  # still under the line: approaching it
                if touches < pre_touch:
                    continue                       # approaching needs a longer, cleaner line
                dist = float((post_line[-1] - close[-1]) / post_line[-1] * 100)
                if dist > max_dist or dist < -1.0:
                    continue
                st = "pre"
                extra = dict(dist=round(dist, 2),
                             dry=round(float(vol[-10:].mean() / vlast), 2) if vlast > 0 else 0.0)
            cand = dict(
                a=int(a), ya=round(float(high[a]), 2), e=round(float(line[-1]), 2), t=touches, st=st,
                dp=round(float((high[a:].max() - low[a:].min()) / high[a:].max() * 100), 1), **extra)
            key = (touches, b - a)
            if best_key is None or key > best_key:
                best, best_key = cand, key
    return best


def candle_pattern(o, h, l, c, s10, s20, s50, back=3, min_wick=0.3, opp_max=0.3):
    """Latest hammer / bullish pin (bull) or shooting star / bearish pin (bear) in the last `back` bars.
    The long wick must be at least 2x the body and the opposite wick must be small.
    Returns a dict or None. `ns` says which SMA (10, 20 or 50) the candle's low touched."""
    n = len(h)
    for age in range(min(back, n)):
        i = n - 1 - age
        rng = h[i] - l[i]
        if not rng > 0:
            continue
        body = abs(c[i] - o[i])
        up = h[i] - max(o[i], c[i])
        lo = min(o[i], c[i]) - l[i]
        if lo >= min_wick * rng and lo >= 2 * body and up <= opp_max * rng:
            t, wk = "bull", lo / rng
        elif up >= min_wick * rng and up >= 2 * body and lo <= opp_max * rng:
            t, wk = "bear", up / rng
        else:
            continue
        ns = None
        for m_, name in ((s10[i], "10"), (s20[i], "20"), (s50[i], "50")):
            if not np.isnan(m_) and l[i] <= m_ * 1.01 and c[i] >= m_ * 0.99:
                ns = name
                break
        return dict(age=age, t=t, wk=round(float(wk) * 100, 1), ns=ns)
    return None


def build_page(path="screener.html", log=print):
    prices = scanner.load_prices()
    m = scanner.compute_all(prices)
    idx = get_indices(log)
    idx_syms = {x for lst in idx.values() for x in lst}
    # Rows kept in the page: liquid stocks above 10 INR with ADR above 2%, plus every index member.
    # SMA, ADR, volume, RS and performance filters all run inside the page itself.
    keep = ((m["Close"] > 10) & (m["AvgVol30"] > 50_000) & (m["ADR%"] > 2.0)) | m["Symbol"].isin(idx_syms)
    loose = m[keep]
    log(f"{len(loose)} stocks go into the page; fetching market caps (first run takes a while) ...")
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
        H, Lw, Cw, Vw = (t[c].to_numpy(dtype=float) for c in ("High", "Low", "Close", "Volume"))
        tl = trendline_setup(H, Lw, Cw, Vw)
        Ow = t["Open"].to_numpy(dtype=float)
        s10 = g["Close"].rolling(10).mean().tail(VIEW).to_numpy(dtype=float)
        s20 = g["Close"].rolling(20).mean().tail(VIEW).to_numpy(dtype=float)
        s50 = g["Close"].rolling(50).mean().tail(VIEW).to_numpy(dtype=float)
        cp = candle_pattern(Ow, H, Lw, Cw, s10, s20, s50)
        mc = caps.get(x["Symbol"])
        rows.append(dict(
            s=x["Symbol"], c=r(x["Close"]), ch=r(x["Chg%"]), adr=r(x["ADR%"]), v=int(x["AvgVol30"]),
            mc=None if not mc else r(mc / 1e9, 1), p1=r(x["Perf1M%"], 1), p3=r(x["Perf3M%"], 1),
            p6=r(x["Perf6M%"], 1), p12=r(x["Perf12M%"], 1), fh=r(x["FromHigh%"], 1),
            vr=r(x["VolRatio"]), rs=r(x["RS"], 0),
            d=t[["Open", "High", "Low", "Close", "Volume"]].round(2).values.tolist(), m=sm, tl=tl, cp=cp))
    present = {x["s"] for x in rows}
    idx_out = {n: [s for s in lst if s in present] for n, lst in idx.items()}
    idx_out = {n: lst for n, lst in idx_out.items() if lst}
    idx_all = sorted({s for lst in idx_out.values() for s in lst})  # preloaded "NSE indices (all)" list
    html = TEMPLATE.replace("__DATE__", prices["Date"].max().strftime("%d %b %Y")).replace(
        "__DATA__", json.dumps({"dates": dates, "rows": rows, "idx": idx_out, "idxAll": idx_all},
                               separators=(",", ":")))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(html, encoding="utf-8")
    log(f"Saved {path} ({len(html) / 1e6:.1f} MB, {len(rows)} stocks, {len(idx_all)} index stocks preloaded)")
    return path


# ---------------------------------------------------------------- PWA (installable app)
MANIFEST = {
    "name": "NSE Screener", "short_name": "Screener", "start_url": "./", "scope": "./",
    "display": "standalone", "background_color": "#000000", "theme_color": "#000000",
    "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
              {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}],
}

SW_JS = r'''const CACHE = "screener-v4";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  e.respondWith(fetch(e.request).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match(e.request)));
});
'''

CANDLES = [  # (low, high, body_low, body_high, up), fractions of the icon height
    (0.20, 0.42, 0.24, 0.36, True),
    (0.26, 0.50, 0.32, 0.46, False),
    (0.32, 0.58, 0.36, 0.54, True),
    (0.40, 0.68, 0.44, 0.64, True),
    (0.48, 0.78, 0.52, 0.74, True),
    (0.58, 0.90, 0.62, 0.86, True),
]
BG = (14, 16, 19)


def _icon_px(x, y, s):
    fx, fy = x / s, 1 - y / s
    for i, (lo, hi, blo, bhi, up) in enumerate(CANDLES):
        cx = 0.14 + i * 0.14
        col = (38, 201, 154) if up else (255, 90, 82)
        if abs(fx - cx) <= 0.04 and blo <= fy <= bhi:
            return col
        if abs(fx - cx) <= 0.008 and lo <= fy <= hi:
            return col
    return BG


def _png(size, px):
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter type: none
        for x in range(size):
            raw.extend(px(x, y, size))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def write_pwa(folder="site", log=print):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(MANIFEST, indent=1), encoding="utf-8")
    (out / "sw.js").write_text(SW_JS, encoding="utf-8")
    for size in (192, 512):
        (out / f"icon-{size}.png").write_bytes(_png(size, _icon_px))
    log("PWA files written: manifest.json, sw.js, icon-192.png, icon-512.png")
