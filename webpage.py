"""Builds the Screener site: site/index.html plus the PWA files (manifest, service worker, icons).
Everything (filters, saved screens, lists, flags, charts) runs inside the page."""
import io
import json
import math
import struct
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import requests

import earnings
import nse_index
import scanner

VIEW = 500  # candles stored per stock (about one year)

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
    "Nifty Midcap 100": ["ind_niftymidcap100list.csv"],
    "Nifty Defence": ["ind_niftyindiadefence_list.csv", "ind_niftyindiadefencelist.csv", "ind_niftyinddefence_list.csv"],
    "Nifty Infra": ["ind_niftyinfralist.csv", "ind_niftyinfra_list.csv"],
    "Nifty PSE": ["ind_niftypselist.csv", "ind_niftypse_list.csv"],
    "Nifty Consumption": ["ind_niftyconsumptionlist.csv", "ind_niftyconsumption_list.csv"],
    "Nifty Consumer Durables": ["ind_niftyconsumerdurableslist.csv", "ind_niftyconsumerdurables_list.csv"],
    "Nifty Media": ["ind_niftymedialist.csv", "ind_niftymedia_list.csv"],
    "Nifty Commodities": ["ind_niftycommoditieslist.csv", "ind_niftycommodities_list.csv"],
    "Nifty EV & New Age Auto": ["ind_niftyevnewageautomotive_list.csv", "ind_niftyevandnewageautomotive_list.csv", "ind_niftyev_list.csv"],
    "Nifty Housing": ["ind_niftyhousing_list.csv", "ind_niftyhousinglist.csv"],
    "Nifty India Manufacturing": ["ind_niftyindiamanufacturing_list.csv", "ind_niftyindiamfg_list.csv"],
    "Nifty Chemicals": ["ind_niftychemicals_list.csv", "ind_niftychemicalslist.csv"],
    "Nifty Tourism": ["ind_niftyindiatourism_list.csv", "ind_niftyindtourism_list.csv"],
    "Nifty Services Sector": ["ind_niftyservicelist.csv", "ind_niftyservicessector_list.csv", "ind_niftyservices_list.csv"],
    "Nifty Mobility": ["ind_niftymobility_list.csv", "ind_niftymobilitylist.csv"],
    "Nifty India Digital": ["ind_niftyindiadigital_list.csv", "ind_niftyinddigital_list.csv"],
    "Nifty MNC": ["ind_niftymnclist.csv", "ind_niftymnc_list.csv"],
    "Nifty Fin Services ex-Bank": ["ind_niftyfinancialservicesexbank_list.csv", "ind_niftyfinserviceexbank_list.csv", "ind_niftyfinservicesexbank_list.csv"],
}
INDEX_BASES = ["https://www.niftyindices.com/IndexConstituent/",
               "https://archives.nseindia.com/content/indices/",
               "https://nsearchives.nseindia.com/content/indices/"]

# NSE index -> (TradingView symbol, Yahoo Finance tickers to try). Used for the "NSE indices (all)" chart list.
INDEX_TICKERS = {
    "Nifty 50": ("NIFTY", ["^NSEI"]),
    "Bank Nifty": ("BANKNIFTY", ["^NSEBANK"]),
    "Nifty Financial Services": ("CNXFINANCE", ["NIFTY_FIN_SERVICE.NS", "^CNXFIN"]),
    "Nifty Auto": ("CNXAUTO", ["^CNXAUTO"]),
    "Nifty Pharma": ("CNXPHARMA", ["^CNXPHARMA"]),
    "Nifty PSU Bank": ("CNXPSUBANK", ["^CNXPSUBANK"]),
    "Nifty IT": ("CNXIT", ["^CNXIT"]),
    "Nifty Metal": ("CNXMETAL", ["^CNXMETAL"]),
    "Nifty FMCG": ("CNXFMCG", ["^CNXFMCG"]),
    "Nifty Realty": ("CNXREALTY", ["^CNXREALTY"]),
    "Nifty Private Bank": ("NIFTYPVTBANK", ["NIFTY_PVT_BANK.NS"]),
    "Nifty Oil & Gas": ("NIFTY_OIL_AND_GAS", ["NIFTY_OIL_AND_GAS.NS", "^CNXOILGAS"]),
    "Nifty Healthcare": ("NIFTY_HEALTHCARE", ["NIFTY_HEALTHCARE.NS"]),
    "Nifty Energy": ("CNXENERGY", ["^CNXENERGY"]),
    "Nifty Midcap 100": ("CNXMIDCAP", ["NIFTY_MIDCAP_100.NS", "^CRSMID"]),
    "Nifty Defence": ("NIFTY_IND_DEFENCE", []),
    "Nifty Infra": ("CNXINFRA", []),
    "Nifty PSE": ("CNXPSE", []),
    "Nifty Consumption": ("CNXCONSUMPTION", []),
    "Nifty Consumer Durables": ("NIFTY_CONSR_DURBL", []),
    "Nifty Media": ("CNXMEDIA", []),
    "Nifty Commodities": ("CNXCOMMODITIES", []),
    "Nifty EV & New Age Auto": ("NIFTY_EV", []),
    "Nifty Housing": ("NIFTY_HOUSING", []),
    "Nifty India Manufacturing": ("NIFTYINDIAMFG", []),
    "Nifty Chemicals": ("NIFTYCHEMICALS", []),
    "Nifty Tourism": ("NIFTYINDTOURISM", []),
    "Nifty Services Sector": ("NIFTYSERVSECTOR", []),
    "Nifty Mobility": ("NIFTYMOBILITY", []),
    "Nifty India Digital": ("NIFTYINDDIGITAL", []),
    "Nifty MNC": ("NIFTYMNC", []),
    "Nifty Fin Services ex-Bank": ("NIFTYFINSEREXBNK", []),
}

SECTORS = {}  # symbol -> NSE industry (macro sector), filled from the index constituent files
SECTOR_FILES = ["ind_niftytotalmarket_list.csv", "ind_nifty500list.csv", "ind_niftymicrocap250_list.csv"]

TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#e8eaed">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon-192.png">
<title>Screener</title>
<style>
:root{--bg:#e8eaed;--card:#dce0e5;--fg:#111;--mut:#535a63;--bd:#c3c8cf;--up:#0a9d74;--dn:#e5322d;color-scheme:light}
:root[data-theme=dark]{--bg:#000;--card:#111;--fg:#fff;--mut:#9a9a9a;--bd:#2a2a2a;--up:#26c99a;--dn:#ff5a52;color-scheme:dark}
body{margin:0;background:var(--bg);color:var(--fg);font:13px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1400px;margin:0 auto;width:100%;box-sizing:border-box;padding:env(safe-area-inset-top) 6px 0}
#top{display:contents}
#tbar{position:sticky;top:0;z-index:6;background:linear-gradient(100deg,#111827,#1f2937 70%,#374151);margin:6px 0 0;padding:6px;border-radius:10px}
#tbar>button,#tbar>.gwrap>button,#tbar>.scrwrap>button{background:#ffffff1f;border-color:#ffffff40;color:#fff}
#tbar #cnt{color:#fff}
#res{padding:8px 0 calc(64px + env(safe-area-inset-bottom))}
#btn{position:fixed;left:8px;bottom:calc(8px + env(safe-area-inset-bottom));z-index:20;box-shadow:0 3px 10px rgba(0,0,0,.35)}
#bt{margin:12px 0;scroll-margin-top:130px}
h1{font-size:17px;margin:0 0 1px}.mut{color:var(--mut);font-size:11px}
.hd{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;padding-top:6px}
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
.seg{display:flex;gap:5px;flex-wrap:wrap}.seg button{padding:5px 10px;font-size:13px;min-height:32px}
.tw{overflow-x:auto;border:1px solid var(--bd);border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}
th,td{padding:6px 8px;text-align:right;border-bottom:1px solid var(--bd)}th:first-child,td:first-child{text-align:left}th{color:var(--mut);font-weight:500}tr[onclick]{cursor:pointer}
.up{color:var(--up)}.dn{color:var(--dn)}
.grid{display:grid;gap:10px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:6px}
.ch{display:flex;justify-content:space-between;align-items:center;padding:0 3px;gap:6px}
.sub{font-size:11px;color:var(--mut);padding:1px 3px 0}.sub b{color:var(--fg)}
.adr{font-size:11px;color:var(--mut);margin-left:6px}.adr b{color:var(--fg)}
.fgrid{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.fbtn{min-height:34px;max-width:100%;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg);padding:6px 11px;font-size:13px;display:inline-flex;align-items:center;gap:6px;cursor:pointer;font-family:inherit}
.fbtn span{color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px}
.fbtn b{font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:140px}
.fbtn.on{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.fbtn.on span{color:var(--bg);opacity:.7}
.pbar{display:flex;align-items:center;gap:8px;flex-wrap:nowrap}
#pb{flex-wrap:nowrap;overflow-x:auto;gap:2px;padding:0}
#tbar #pb button.on{background:#fff!important;color:#1f2937!important;box-shadow:none}
#pb button{background:transparent;border:0;color:#fff;padding:6px 8px;font-weight:500;border-radius:8px;white-space:nowrap}
#pb button.on{background:linear-gradient(135deg,#4b5563,#1f2937);box-shadow:inset 0 0 0 1px #ffffff80;color:#fff}
#cnt{margin-left:auto;white-space:nowrap;color:var(--mut);font-size:13px}
.fg{display:flex;flex-direction:column;gap:8px}
.fg select,.fg input{width:100%;padding:10px;font-size:16px;box-sizing:border-box}
.fg label{display:flex;flex-direction:column;gap:4px;font-size:13px;color:var(--mut)}
.pop{position:fixed;left:0;top:0;overflow:auto;box-sizing:border-box;background:var(--bg);border:1px solid var(--bd);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.4);padding:10px 12px;z-index:30}
.pop-h{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;font-size:15px}
.fpx{position:fixed;z-index:40;width:250px;max-width:calc(100vw - 16px);background:var(--bg);border:1px solid var(--bd);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.4);padding:8px 0;font-size:14px}
.fpx-h{padding:4px 12px 6px;color:var(--mut);font-size:13px}
.dots{display:flex;gap:10px;padding:6px 12px 8px;flex-wrap:wrap}
.dot{width:22px;height:22px;border-radius:50%;cursor:pointer;border:2px solid transparent;box-sizing:border-box}
.dot.sel{border-color:var(--fg)}
.fpx-i{padding:9px 12px;cursor:pointer}
.fpx-i:hover,.fpx-l:hover{background:var(--card)}
.fpx-l{padding:7px 12px 7px 16px;font-size:13px;cursor:pointer}
.fpx-sep{height:1px;background:var(--bd);margin:4px 0}
.ax{fill:var(--mut);font-size:9px}
textarea{width:100%;box-sizing:border-box;height:60px;margin-top:8px}
#mk{margin-top:6px}#mks{font-size:13px}
.pill{display:inline-flex;gap:6px;align-items:center;border:1px solid var(--bd);border-radius:99px;padding:6px 10px;background:var(--card);cursor:pointer;font-size:12px;margin:0 6px 6px 0}
.pill.on{background:var(--fg);color:var(--bg)}
#mkb table tr[onclick].on td{background:var(--card);font-weight:600}
#mk>summary,#fl>summary{display:none}
#mk,#fl{margin-top:6px}
#mk:not([open]),#fl:not([open]){display:none}
th.srt{cursor:pointer;user-select:none}
#cnt{font-size:11px;line-height:1.15;text-align:right}
#tb th:first-child,#tb td:first-child{position:sticky;left:0;background:var(--bg);z-index:1}
[data-fs]{min-width:32px;min-height:32px;margin:-7px 0;align-items:center;justify-content:center}
.rules{border:0;padding:0}.rules summary{font-weight:500;color:var(--mut);padding:4px 0}
#fpb.multi .fg+.fg{margin-top:14px;border-top:1px solid var(--bd);padding-top:10px}
#fpb.multi .fg::before{content:attr(data-t);font-size:13px;font-weight:600}
.fg input[type=checkbox]{width:auto;align-self:flex-start}
#wl{max-width:130px}
#ixc{margin-bottom:10px}
.ixl{display:flex;flex-wrap:wrap;gap:4px 6px;margin-top:6px}
.ixl span{cursor:pointer;font-size:11px;border:1px solid var(--bd);border-radius:99px;padding:2px 8px;display:inline-flex;gap:5px;align-items:center}
.ixl i{width:8px;height:8px;border-radius:2px;display:inline-block}
</style></head><body><main>
<div id="top">
 <div class="hd"><div><h1>Screener</h1><div class="mut">NSE momentum · data as of __DATE__</div></div></div>
 <div class="bar" id="hbar">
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
  <div class="scrwrap"><button id="wlb" class="tg" style="max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" onclick="toggleWlMenu(event)">All stocks ▾</button><div class="smenu" id="wmenu" hidden></div></div>
  <div class="scrwrap lwrap"><button class="tg" onclick="toggleListMenu(event)">☰ Watchlist ▾</button><div class="smenu" id="lmenu" hidden></div></div>
  <button id="mkbtn" class="tg" onclick="tgDet('mk')">Market</button><button id="flbtn" class="tg" onclick="tgDet('fl')">Filters</button>
 </div>
 <details id="mk"><summary id="mks">Market</summary><div id="mkb"></div></details>
 <details id="fl"><summary>Filters</summary><div class="fgrid"><button class="fbtn" id="fbtn_pc" onclick="fbtap('pc')"><span>Price (INR)</span><b id="fb_pc"></b></button><button class="fbtn" id="fbtn_mc" onclick="fbtap('mc')"><span>Mkt cap (B INR)</span><b id="fb_mc"></b></button><button class="fbtn" id="fbtn_vo" onclick="fbtap('vo')"><span>Avg volume (K)</span><b id="fb_vo"></b></button><button class="fbtn" id="fbtn_ad" onclick="fbtap('ad')"><span>ADR %</span><b id="fb_ad"></b></button><button class="fbtn" id="fbtn_hi" onclick="fbtap('hi')"><span>% below 52W high</span><b id="fb_hi"></b></button><button class="fbtn" id="fbtn_vs" onclick="fbtap('vs')"><span>Volume spike (x avg)</span><b id="fb_vs"></b></button><button class="fbtn" id="fbtn_to" onclick="fbtap('to')"><span>Avg turnover (Cr INR)</span><b id="fb_to"></b></button><button class="fbtn" id="fbtn_r2" onclick="fbtap('r2')"><span>RSI(2)</span><b id="fb_r2"></b></button><button class="fbtn" id="fbtn_nh" onclick="fbtap('nh')"><span>52W High / Low</span><b id="fb_nh"></b></button><button class="fbtn" id="fbtn_rs" onclick="fbtap('rs')"><span>RS rating (1-99)</span><b id="fb_rs"></b></button><button class="fbtn" id="fbtn_p1" onclick="fbtap('p1')"><span>Perf 1M %</span><b id="fb_p1"></b></button><button class="fbtn" id="fbtn_p3" onclick="fbtap('p3')"><span>Perf 3M %</span><b id="fb_p3"></b></button><button class="fbtn" id="fbtn_p6" onclick="fbtap('p6')"><span>Perf 6M %</span><b id="fb_p6"></b></button><button class="fbtn" id="fbtn_p12" onclick="fbtap('p12')"><span>Perf 12M %</span><b id="fb_p12"></b></button><button class="fbtn" id="fbtn_ff" onclick="fbtap('ff')"><span>Flags</span><b id="fb_ff"></b></button><button class="fbtn" id="fbtn_ix" onclick="fbtap('ix')"><span>Index</span><b id="fb_ix"></b></button><button class="fbtn" id="fbtn_tl" onclick="fbtap('tl')"><span>Trendline</span><b id="fb_tl"></b></button><button class="fbtn" id="fbtn_cp" onclick="fbtap('cp')"><span>Candle</span><b id="fb_cp"></b></button><button class="fbtn" id="fbtn_stk0" onclick="fbtap('stk0')"><span>SMA 1</span><b id="fb_stk0"></b></button><button class="fbtn" id="fbtn_stk1" onclick="fbtap('stk1')"><span>SMA 2</span><b id="fb_stk1"></b></button><button class="fbtn" id="fbtn_stk2" onclick="fbtap('stk2')"><span>SMA 3</span><b id="fb_stk2"></b></button><button class="fbtn" id="fbtn_stk3" onclick="fbtap('stk3')"><span>SMA 4</span><b id="fb_stk3"></b></button><button class="fbtn" id="fbtn_stk4" onclick="fbtap('stk4')"><span>SMA 5</span><b id="fb_stk4"></b></button><button class="fbtn" onclick="resetBtn()">↺ Reset filters</button></div></details>
<div id="fstore" hidden><div class="fg" data-id="pc" data-k="num" data-t="Price (INR)"><select id="c_pc"><option value="off">Off</option><option value="above" selected>Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_pc" value="20" step="any"></label><label>To (between / outside)<input type="number" id="b_pc" value="0" step="any"></label></div><div class="fg" data-id="mc" data-k="num" data-t="Mkt cap (B INR)"><select id="c_mc"><option value="off">Off</option><option value="above" selected>Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_mc" value="10" step="any"></label><label>To (between / outside)<input type="number" id="b_mc" value="0" step="any"></label></div><div class="fg" data-id="vo" data-k="num" data-t="Avg volume (K)"><select id="c_vo"><option value="off">Off</option><option value="above" selected>Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><select id="d_vo"><option value="1">1D</option><option value="10">10D</option><option value="20">20D</option><option value="30" selected>30D</option><option value="60">60D</option></select><label>Value<input type="number" id="a_vo" value="100" step="any"></label><label>To (between / outside)<input type="number" id="b_vo" value="0" step="any"></label></div><div class="fg" data-id="ad" data-k="num" data-t="ADR %"><select id="c_ad"><option value="off">Off</option><option value="above" selected>Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><select id="d_ad"><option value="5">5D</option><option value="20" selected>20D</option></select><label>Value<input type="number" id="a_ad" value="3" step="any"></label><label>To (between / outside)<input type="number" id="b_ad" value="0" step="any"></label></div><div class="fg" data-id="hi" data-k="num" data-t="% below 52W high"><select id="c_hi"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_hi" value="100" step="any"></label><label>To (between / outside)<input type="number" id="b_hi" value="0" step="any"></label></div><div class="fg" data-id="vs" data-k="num" data-t="Volume spike (x avg)"><select id="c_vs"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_vs" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_vs" value="0" step="any"></label></div><div class="fg" data-id="rs" data-k="num" data-t="RS rating (1-99)"><select id="c_rs"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_rs" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_rs" value="0" step="any"></label></div><div class="fg" data-id="p1" data-k="num" data-t="Perf 1M %"><select id="c_p1"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_p1" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_p1" value="0" step="any"></label></div><div class="fg" data-id="p3" data-k="num" data-t="Perf 3M %"><select id="c_p3"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_p3" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_p3" value="0" step="any"></label></div><div class="fg" data-id="p6" data-k="num" data-t="Perf 6M %"><select id="c_p6"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_p6" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_p6" value="0" step="any"></label></div><div class="fg" data-id="p12" data-k="num" data-t="Perf 12M %"><select id="c_p12"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><label>Value<input type="number" id="a_p12" value="0" step="any"></label><label>To (between / outside)<input type="number" id="b_p12" value="0" step="any"></label></div><div class="fg" data-id="to" data-k="num" data-t="Avg turnover (Cr INR)"><select id="c_to"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><select id="d_to"><option value="1">1D</option><option value="10">10D</option><option value="20" selected>20D</option><option value="30">30D</option><option value="60">60D</option></select><label>Value<input type="number" id="a_to" value="5" step="any"></label><label>To (between / outside)<input type="number" id="b_to" value="0" step="any"></label></div><div class="fg" data-id="r2" data-k="num" data-t="RSI(2)"><select id="c_r2"><option value="off" selected>Off</option><option value="above">Above</option><option value="below">Below</option><option value="between">Between</option><option value="outside">Outside</option><option value="equal">Equal</option></select><select id="d_r2"><option value="1" selected>today</option><option value="3">any of last 3D</option><option value="5">any of last 5D</option><option value="10">any of last 10D</option></select><label>Value<input type="number" id="a_r2" value="10" step="any"></label><label>To (between / outside)<input type="number" id="b_r2" value="0" step="any"></label></div><div class="fg" data-id="nhk" data-k="sel" data-t="52W High / Low"><select id="nhk"><option value="any" selected>any</option><option value="high">New 52W high</option><option value="low">New 52W low</option><option value="both">High or low</option></select></div><div class="fg" data-id="nhd" data-k="sel" data-t="Within"><select id="nhd"><option value="0" selected>today</option><option value="2">3 days</option><option value="4">5 days</option><option value="9">10 days</option></select></div><div class="fg" data-id="so" data-k="sel" data-t="Sort by"><select id="so"><option value="p3" selected>Perf 3M%</option><option value="p1">Perf 1M%</option><option value="p6">Perf 6M%</option><option value="p12">Perf 12M%</option><option value="rs">RS rating</option><option value="fh">Near 52W high</option><option value="vr">Volume spike</option><option value="adr">ADR%</option><option value="ch">Chg%</option><option value="bvk">Breakout volume</option><option value="tdk">Closest to trendline</option><option value="mc">Mkt cap</option><option value="r2v">RSI(2)</option></select></div><div class="fg" data-id="sd" data-k="sel" data-t="Sort order"><select id="sd"><option value="desc" selected>High → Low</option><option value="asc">Low → High</option></select></div><div class="fg" data-id="ff" data-k="sel" data-t="Flags"><select id="ff"><option value="" selected>All flags</option><option value="none">No flag</option><option value="0">🔴 Red</option><option value="1">🔵 Blue</option><option value="2">🟢 Green</option><option value="3">🟡 Yellow</option><option value="4">🟣 Purple</option><option value="5">🩵 Cyan</option><option value="6">🩷 Pink</option></select></div><div class="fg" data-id="ix" data-k="sel" data-t="Index"><select id="ix"><option value="" selected>All indices</option></select></div><div class="fg" data-id="tlst" data-k="sel" data-t="TL stage"><select id="tlst"><option value="any" selected>any</option><option value="pre">approaching</option><option value="brk">breakout</option></select></div><div class="fg" data-id="tld" data-k="sel" data-t="TL breakout within"><select id="tld"><option value="99" selected>within 5d</option><option value="3">within 3d</option><option value="1">today/yest.</option><option value="0">today</option></select></div><div class="fg" data-id="tlt" data-k="sel" data-t="TL min touches"><select id="tlt"><option value="3" selected>3</option><option value="4">4</option><option value="5">5</option></select></div><div class="fg" data-id="tlv" data-k="sld" data-t="TL min breakout vol"><input type="range" id="tlv" min="0" max="4" step=".1" value="0"></div><div class="fg" data-id="tlp" data-k="sld" data-t="TL max base depth %"><input type="range" id="tlp" min="10" max="100" step="5" value="100"></div><div class="fg" data-id="tldist" data-k="sld" data-t="TL max below line %"><input type="range" id="tldist" min="0" max="20" step=".5" value="20"></div><div class="fg" data-id="tldry" data-k="sld" data-t="TL max vol dry-up"><input type="range" id="tldry" min="0" max="3" step=".1" value="3"></div><div class="fg" data-id="tlo" data-k="chk" data-t="TL setups only"><input type="checkbox" id="tlo"></div><div class="fg" data-id="tlu" data-k="chk" data-t="TL uptrend (SMA50 > SMA200)"><input type="checkbox" id="tlu"></div><div class="fg" data-id="cpt" data-k="sel" data-t="Candle type"><select id="cpt"><option value="any" selected>any</option><option value="bull">hammer / bullish pin</option><option value="bear">shooting star / bearish pin</option></select></div><div class="fg" data-id="cpd" data-k="sel" data-t="Candle within"><select id="cpd"><option value="0">today</option><option value="1">2 days</option><option value="2" selected>3 days</option></select></div><div class="fg" data-id="cpw" data-k="sld" data-t="Candle min wick %"><input type="range" id="cpw" min="30" max="80" step="5" value="30"></div><div class="fg" data-id="cpn" data-k="chk" data-t="Candle at SMA10/20/50"><input type="checkbox" id="cpn"></div><div class="fg" data-id="cpu" data-k="chk" data-t="Candle uptrend"><input type="checkbox" id="cpu"></div><div class="fg" data-id="stk0" data-k="stk" data-t="SMA 1"><select id="stk0l"><option value="C" selected>Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><select id="stk0o"><option value=">" selected>&gt;</option><option value="<">&lt;</option><option value="=">=</option></select><select id="stk0r"><option value="C">Close</option><option value="10" selected>SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><label><input type="checkbox" id="stk0c"> enabled</label></div><div class="fg" data-id="stk1" data-k="stk" data-t="SMA 2"><select id="stk1l"><option value="C">Close</option><option value="10" selected>SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><select id="stk1o"><option value=">" selected>&gt;</option><option value="<">&lt;</option><option value="=">=</option></select><select id="stk1r"><option value="C">Close</option><option value="10">SMA10</option><option value="20" selected>SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><label><input type="checkbox" id="stk1c"> enabled</label></div><div class="fg" data-id="stk2" data-k="stk" data-t="SMA 3"><select id="stk2l"><option value="C">Close</option><option value="10">SMA10</option><option value="20" selected>SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><select id="stk2o"><option value=">" selected>&gt;</option><option value="<">&lt;</option><option value="=">=</option></select><select id="stk2r"><option value="C">Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50" selected>SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><label><input type="checkbox" id="stk2c"> enabled</label></div><div class="fg" data-id="stk3" data-k="stk" data-t="SMA 4"><select id="stk3l"><option value="C">Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50" selected>SMA50</option><option value="150">SMA150</option><option value="200">SMA200</option></select><select id="stk3o"><option value=">" selected>&gt;</option><option value="<">&lt;</option><option value="=">=</option></select><select id="stk3r"><option value="C">Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150" selected>SMA150</option><option value="200">SMA200</option></select><label><input type="checkbox" id="stk3c"> enabled</label></div><div class="fg" data-id="stk4" data-k="stk" data-t="SMA 5"><select id="stk4l"><option value="C">Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150" selected>SMA150</option><option value="200">SMA200</option></select><select id="stk4o"><option value=">" selected>&gt;</option><option value="<">&lt;</option><option value="=">=</option></select><select id="stk4r"><option value="C">Close</option><option value="10">SMA10</option><option value="20">SMA20</option><option value="50">SMA50</option><option value="150">SMA150</option><option value="200" selected>SMA200</option></select><label><input type="checkbox" id="stk4c"> enabled</label></div></div>
 <div class="bar" id="tbar"><div class="seg" id="pb"></div>
  <button id="vt" class="tg" onclick="toggleView()">▦ Charts</button>
  <div class="gwrap"><button id="gb" class="ibtn" title="Grid" onclick="toggleGp()"></button>
   <div class="gp" id="gp" hidden><button class="tg" onclick="setGrid(1,0)">Auto (full size)</button><div id="gc"></div><div class="mut" id="gt"></div></div>
  </div>
  <div class="scrwrap sortwrap"><button id="sob" class="tg" onclick="toggleSort(event)">⇅ Sort</button><div class="smenu" id="sortmenu" hidden></div></div>
  <div class="scrwrap"><button id="smab" class="tg" style="padding:6px 9px" onclick="toggleSma(event)">Indicators ▾</button><div class="smenu" id="smamenu" style="width:170px" hidden></div></div>
  <button id="tfb" class="tg" style="padding:6px 9px" title="Daily / Weekly" onclick="togTF()">D</button><button id="lgb" class="tg" style="padding:6px 9px" title="Auto / Log" onclick="togLog()">Auto</button>
  <span id="cnt"></span>
 </div>
</div>
<div id="res"><div id="ixc"></div>
 <div class="tw" id="twrap" style="display:none"><table id="tb"></table></div>
 <div id="gr" class="grid"></div>
 <div id="nores" class="mut" style="text-align:center;padding:24px 0" hidden>No stocks match. Change or reset your filters.</div>
 <div id="bt" hidden><div id="btb" class="mut"></div></div>
<button id="btn" class="tg" onclick="togBt()">📊 Backtest history</button>
<textarea id="tv" readonly hidden></textarea>
</div>
</main>
<div id="fpx" class="fpx" style="display:none"><div class="fpx-h">Flag / Unflag <b id="fpxs"></b></div><div class="dots" id="fpxd"></div><div class="fpx-i" onclick="fpUnflagAll()">Unflag all symbols</div><div class="fpx-sep"></div><div class="fpx-i" onclick="fpWatch()">Add <b id="fpxw1"></b> to watchlist ›</div><div id="fpxl"></div><div class="fpx-i" id="fpxo">See overview ↗</div></div>
<div class="pop" id="fpop" style="display:none"><div class="pop-h"><b id="fph"></b><button onclick="fclose()">Done</button></div><div id="fpb"></div></div>

<div id="boot" style="position:fixed;inset:0;z-index:99;display:flex;align-items:center;justify-content:center;background:#0e1013;color:#c9ccd1;font:16px sans-serif">Loading screener…</div>
<script src="ui.js"></script>
<script>
const D=__DATA__,$=id=>document.getElementById(id),RT=document.documentElement,COL=["#f6c744","#ff8a3d","#4aa3ff","#b36bff","#8a8a8a"],PER={"1W":5,"1M":21,"3M":63,"6M":126,"YTD":0,"1Y":252,"2Y":999},PRE="NSE indices (all)";
const GI='<svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.6"><rect x="2" y="2" width="5.5" height="5.5" rx="1"/><rect x="10.5" y="2" width="5.5" height="5.5" rx="1"/><rect x="2" y="10.5" width="5.5" height="5.5" rx="1"/><rect x="10.5" y="10.5" width="5.5" height="5.5" rx="1"/></svg>';
const FC=["#ff5a52","#2f81f7","#7bc67e","#f6c744","#b36bff"],FN=["Red","Blue","Green","Yellow","Purple"],FE=["\ud83d\udd34","\ud83d\udd35","\ud83d\udfe2","\ud83d\udfe1","\ud83d\udfe3"];
const NUM=["c_to","a_to","b_to","d_to","c_r2","a_r2","b_r2","d_r2","nhk","nhd","c_pc", "a_pc", "b_pc", "c_mc", "a_mc", "b_mc", "c_vo", "a_vo", "b_vo", "d_vo", "c_ad", "a_ad", "b_ad", "d_ad", "c_hi", "a_hi", "b_hi", "c_vs", "a_vs", "b_vs", "c_rs", "a_rs", "b_rs", "c_p1", "a_p1", "b_p1", "c_p3", "a_p3", "b_p3", "c_p6", "a_p6", "b_p6", "c_p12", "a_p12", "b_p12", "so", "sd", "ff", "ix", "tlst", "tld", "tlt", "tlv", "tlp", "tldist", "tldry", "cpt", "cpd", "cpw", "stk0l", "stk0o", "stk0r", "stk1l", "stk1o", "stk1r", "stk2l", "stk2o", "stk2r", "stk3l", "stk3o", "stk3r", "stk4l", "stk4o", "stk4r"],CHK=["tlo", "tlu", "cpn", "cpu", "stk0c", "stk1c", "stk2c", "stk3c", "stk4c"],DEF={"c_to":"off","a_to":"5","b_to":"0","d_to":"20","c_r2":"off","a_r2":"10","b_r2":"0","d_r2":"1","nhk":"any","nhd":"0","c_pc": "above", "a_pc": "20", "b_pc": "0", "c_mc": "above", "a_mc": "10", "b_mc": "0", "c_vo": "above", "a_vo": "100", "b_vo": "0", "d_vo": "30", "c_ad": "above", "a_ad": "3", "b_ad": "0", "d_ad": "20", "c_hi": "off", "a_hi": "100", "b_hi": "0", "c_vs": "off", "a_vs": "0", "b_vs": "0", "c_rs": "off", "a_rs": "0", "b_rs": "0", "c_p1": "off", "a_p1": "0", "b_p1": "0", "c_p3": "off", "a_p3": "0", "b_p3": "0", "c_p6": "off", "a_p6": "0", "b_p6": "0", "c_p12": "off", "a_p12": "0", "b_p12": "0", "so": "p3", "sd": "desc", "ff": "", "ix": "", "tlst": "any", "tld": "99", "tlt": "3", "tlv": "0", "tlp": "100", "tldist": "20", "tldry": "3", "cpt": "any", "cpd": "2", "cpw": "30", "tlo": false, "tlu": false, "cpn": false, "cpu": false, "stk0l": "C", "stk0o": ">", "stk0r": "10", "stk0c": false, "stk1l": "10", "stk1o": ">", "stk1r": "20", "stk1c": false, "stk2l": "20", "stk2o": ">", "stk2r": "50", "stk2c": false, "stk3l": "50", "stk3o": ">", "stk3r": "150", "stk3c": false, "stk4l": "150", "stk4o": ">", "stk4r": "200", "stk4c": false};

let per="YTD",view="c",cols=innerWidth>=900?2:1,rows=innerWidth>=900?3:4,cur="",WL={},SC={},FLG={},FL={},AS=false,CS="",tm,R=[],cardN=0,LW=300,LT=240,rafId=0,svT=0,cvd=null,cad=null,KEEP=0;
let TFW=false,LOGS=false,SMS={10:1,20:1,50:1,200:1},WD=null,D2W=null;const SL=[10,20,50,150,200],CB=12;  // charts drawn per batch; more are added as you scroll
try{if(localStorage.theme)RT.dataset.theme=localStorage.theme;WL=JSON.parse(localStorage.wl||"{}");SC=JSON.parse(localStorage.scr||"{}");FLG=JSON.parse(localStorage.fl||"{}");FL=JSON.parse(localStorage.fl2||"{}");AS=localStorage.as==="1";{const o=JSON.parse(localStorage.opt||"{}");TFW=!!o.w;LOGS=!!o.l;if(o.s)SMS=o.s}CS=localStorage.cs||"";const gg=JSON.parse(localStorage.grid||"null");if(gg){cols=gg.c;rows=gg.r}}catch(e){}
if(Object.keys(FLG).length){for(const n in FLG)for(const s2 in FLG[n])if(FL[s2]==null)FL[s2]=FLG[n][s2];FLG={};try{localStorage.fl2=JSON.stringify(FL);localStorage.removeItem("fl")}catch(e){}}
for(const s2 in FL)if(FL[s2]>4)delete FL[s2];
for(const k in SC)if(!SC[k].v)SC[k]={v:SC[k],fav:false,last:0};
function fillM(x){const c=(x.h0||[]).concat(x.d.map(q=>q[3])),o=c.length-x.d.length;x.m=[10,20,50,150,200].map(n=>{let s=0,k=0;const a=[];for(let i=0;i<c.length;i++){if(c[i]!=null){s+=c[i];k++}if(i>=n&&c[i-n]!=null){s-=c[i-n];k--}if(i>=o)a.push(k===n?Math.round(s/n*100)/100:null)}return a});delete x.h0}
D.rows.concat(D.ipoRows||[]).forEach(x=>{if(!x.m)fillM(x)});
// A stock arrives with its latest TAIL candles only ("lite"). Full history: s/<symbol>.json for one chart,
// full.json for Backtest and the sector chart, which need every stock.
const FULL=new Map(),IO=window.IntersectionObserver?new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){IO.unobserve(e.target);lazyChart(e.target)}}),{rootMargin:"400px"}):null;
let allFull=null,haveAll=false;
function hydrate(x,q){if(!x.lite)return;x.d=q.d;x.h0=q.h0;delete x.m;fillM(x);delete x.r2;delete x.bt;delete x.w;delete x.lite}
async function getJSON(u){const r=await fetch(u,{cache:"no-cache"});if(!r.ok)throw new Error("HTTP "+r.status);const q=await r.json();if(q.v!==D.v)throw new Error("New data is ready. Please reload.");return q}
const why=e=>e.message.startsWith("New data")?e.message:"Could not load. Check your internet and try again.";
function one(x){let p=FULL.get(x.s);if(!p){p=getJSON("s/"+encodeURIComponent(x.s)+".json").then(q=>hydrate(x,q));FULL.set(x.s,p);p.catch(()=>FULL.delete(x.s))}return p}
function loadAll(){if(!allFull){allFull=getJSON("full.json").then(q=>{D.rows.concat(D.ipoRows).forEach(x=>{if(q.rows[x.s])hydrate(x,q.rows[x.s])});haveAll=true});allFull.catch(()=>{allFull=null})}return allFull}
const wait=(i,W,T)=>`<div class="lz" data-i="${i}" data-w="${W}" data-t="${T}" style="height:${T}px;display:flex;align-items:center;justify-content:center" onclick="lazyChart(this)"><span class="mut">Loading…</span></div>`;
function lazyChart(el){const i=+el.dataset.i,x=R[i];if(!x||!el.isConnected)return;el.firstChild.textContent="Loading…";one(x).then(()=>{if(el.isConnected&&R[i]===x)el.outerHTML=chart(x,i,+el.dataset.w,+el.dataset.t)},e=>{if(el.isConnected)el.firstChild.textContent=why(e)+" (tap to retry)"})}
function watchCharts(){document.querySelectorAll("#gr .lz:not([data-o])").forEach(el=>{el.dataset.o=1;if(IO)IO.observe(el);else lazyChart(el)})}
D.irows=D.irows||[];const IPO="IPO (1Y)";D.ipo=D.ipo||[];D.ipoRows=D.ipoRows||[];const ALL=D.rows.concat(D.irows,D.ipoRows),TVS=Object.fromEntries(D.irows.map(x=>[x.s,x.tv]));WL[PRE]=D.irows.length?D.irows.map(x=>x.s):(D.idxAll||[]);WL[IPO]=D.ipo;
const f=(v,d=2)=>v==null?"-":v.toFixed(d),cl=v=>v!=null&&v<0?"dn":"up",sg=v=>(v>=0?"+":"")+f(v),kv=v=>v>=1e6?f(v/1e6)+"M":f(v/1e3,0)+"K";
const avgV=(x,n)=>{const a=x.d.slice(-n);return a.reduce((s,q)=>s+q[4],0)/a.length},adrN=(x,n)=>{const a=x.d.slice(-n);return(a.reduce((s,q)=>s+q[1]/q[2],0)/a.length-1)*100};
let cto=null;
const toN=(x,n)=>{const a=x.d.slice(-n);return a.reduce((s,q)=>s+q[3]*q[4],0)/a.length/1e7};
function rsi2(x){if(x.r2)return x.r2;const d=x.d,n=d.length,o=new Array(n).fill(null);let g=0,l=0;for(let i=1;i<n;i++){const ch=d[i][3]-d[i-1][3],u=ch>0?ch:0,w=ch<0?-ch:0;if(i<=2){g+=u/2;l+=w/2;if(i<2)continue}else{g=(g+u)/2;l=(l+w)/2}o[i]=l===0?100:100-100/(1+g/l)}return x.r2=o}
const setC=(id,v)=>{const el=$(id);if(v===undefined)return;if(el.type==="checkbox")el.checked=!!v;else el.value=v};
const clean=s=>(s||"").replace(/["'<>\\]/g,"").trim();
const sv=()=>{try{saveWL();localStorage.scr=JSON.stringify(SC);localStorage.fl2=JSON.stringify(FL);localStorage.as=AS?"1":"0";localStorage.cs=CS;localStorage.grid=JSON.stringify({c:cols,r:rows});localStorage.opt=JSON.stringify({w:TFW?1:0,l:LOGS?1:0,s:SMS})}catch(e){}};
// Watchlists and flags are shared with the Chart tab through localStorage.
function saveWL(){const o={...WL};delete o[PRE];delete o[IPO];const s=JSON.stringify(o),old=localStorage.wl;if(old!==s){localStorage.wl=s;if(old!=null||s!=="{}")localStorage.wlDirty="1"}}
addEventListener("storage",e=>{if(e.key!=="wl"&&e.key!=="fl2")return;try{const o=JSON.parse(localStorage.wl||"{}");o[PRE]=WL[PRE];o[IPO]=WL[IPO];WL=o;FL=JSON.parse(localStorage.fl2||"{}")}catch(x){return}if(cur&&!cur.startsWith("@f")&&!WL[cur])cur="";wlUI();keepRender()});
function tgDet(id){const d=$(id);d.open=!d.open;$(id==="mk"?"mkbtn":"flbtn").classList.toggle("on",d.open)}
function toggleGp(){closeMenus();const g=$("gp");g.hidden=!g.hidden;if(!g.hidden)fit(g)}
function theme(){const d=RT.dataset.theme==="dark",n=d?"light":"dark";RT.dataset.theme=n;try{localStorage.theme=n}catch(e){}}
function nDays(){if(per==="YTD"){const y=D.dates[D.dates.length-1].slice(0,4);return D.dates.filter(d=>d.slice(0,4)===y).length}return Math.min(PER[per],D.dates.length)}
function chart(x,i,W,T){if(x.lite)return wait(i,W,T);const V=TFW?wv(x):x,DS=TFW?WD:D.dates,Rr=W<200?28:44,PW=W-Rr,N=Math.min(V.d.length,Math.max(TFW?8:2,TFW?Math.ceil(nDays()/5):nDays())),a=V.d.length-N,sl=V.d.slice(a),dt=DS.slice(DS.length-N),bw=PW/N,RH=SMS.rsi?Math.round(T*.2):0,vh0=T*.17,PH=T-vh0-20-RH,vb=T-14-RH;
 const tlPts=x.tl?[x.tl.ya,x.tl.e]:[],allS=V.m.filter((m,j)=>SMS[SL[j]]).flatMap(m=>m.slice(a)).filter(v=>v!=null),lo=Math.min(...sl.map(q=>q[2]),...allS,...tlPts),hi=Math.max(...sl.map(q=>q[1]),...tlPts),vm=Math.max(...sl.map(q=>q[4]))||1,Y=v=>6+(LV(hi)-LV(v))/((LV(hi)-LV(lo))||1)*(PH-8);let g="";
 sl.forEach((q,j)=>{const cx=(j+.5)*bw,c=q[3]>=q[0]?"var(--up)":"var(--dn)",vh=q[4]/vm*vh0;
  g+=`<line x1="${cx}" x2="${cx}" y1="${Y(q[1])}" y2="${Y(q[2])}" stroke="${c}"/><rect x="${cx-bw*.35}" y="${Y(Math.max(q[0],q[3]))}" width="${bw*.7}" height="${Math.max(1,Math.abs(Y(q[0])-Y(q[3])))}" fill="${c}"/><rect x="${cx-bw*.35}" y="${vb-vh}" width="${bw*.7}" height="${vh}" fill="${c}" opacity=".5"/>`});
 V.m.forEach((m,j)=>{if(!SMS[SL[j]])return;const p=m.slice(a).map((v,q)=>v==null?"":`${(q+.5)*bw},${Y(v)}`).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="${COL[j]}" stroke-width="1.2" clip-path="url(#c${i}t${T})"/>`});
 if(SMS[5]){const c=V.d.map(q=>q[3]),p=sl.map((q,j)=>{const k=a+j;return k<4?"":`${(j+.5)*bw},${Y((c[k]+c[k-1]+c[k-2]+c[k-3]+c[k-4])/5)}`}).filter(Boolean).join(" ");g+=`<polyline points="${p}" fill="none" stroke="#00bcd4" stroke-width="1.2" clip-path="url(#c${i}t${T})"/>`}
 if(x.tl){const A0=x.tl.a,A1=x.d.length-1,off=D.dates.length-x.d.length,pts=[];let lw=-1;for(let A=A0;A<=A1;A++){const w=TFW?D2W[A+off]-(DS.length-V.d.length):A;if(w<a)continue;const v=x.tl.ya+(x.tl.e-x.tl.ya)*(A-A0)/((A1-A0)||1),s=`${(w-a+.5)*bw},${Y(v)}`;if(w===lw)pts[pts.length-1]=s;else pts.push(s);lw=w}g+=`<polyline points="${pts.join(" ")}" fill="none" stroke="var(--fg)" stroke-width="1.4"${x.tl.st==="pre"?' stroke-dasharray="4 3"':""} clip-path="url(#c${i}t${T})"/>`}
 for(let t=0;t<5;t++){const v=LOGS?Math.exp(LV(lo)+(LV(hi)-LV(lo))*t/4):lo+(hi-lo)*t/4;g+=`<text x="${PW+3}" y="${Y(v)+3}" class="ax">${f(v,v<100?1:0)}</text>`}
 if(N<=30){const st=Math.ceil(N/5);dt.forEach((d,j)=>{if(j%st===0)g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(8)}/${d.slice(5,7)}</text>`})}
 else{let last="",lx=-99;dt.forEach((d,j)=>{const m=d.slice(0,7);if(m!==last){last=m;const X=(j+.5)*bw;if(j>2&&X-lx>=32&&X<PW-14){lx=X;g+=`<text x="${(j+.5)*bw}" y="${T-2}" class="ax">${d.slice(5,7)}/${d.slice(2,4)}</text>`}}})}
 if(RH){const rsi=rsi2(V);
  const ry=v=>vb+3+(100-v)/100*(RH-6);g+=`<line x1="0" x2="${W}" y1="${vb+1}" y2="${vb+1}" stroke="var(--bd)"/>`+[10,90].map(v=>`<line x1="0" x2="${PW}" y1="${ry(v)}" y2="${ry(v)}" stroke="var(--mut)" stroke-width=".5" stroke-dasharray="3 3"/><text x="${PW+3}" y="${ry(v)+3}" class="ax">${v}</text>`).join("");
  g+=`<polyline points="${sl.map((q,j)=>rsi[a+j]==null?"":`${(j+.5)*bw},${ry(rsi[a+j])}`).filter(Boolean).join(" ")}" fill="none" stroke="#b36bff" stroke-width="1.2"/><text x="2" y="${vb+11}" class="ax">RSI(2) ${f(rsi[rsi.length-1],0)}</text>`}
 (x.er||[]).forEach(e=>{if(e<dt[0]||e>dt[dt.length-1])return;const j=dt.findIndex(d=>d>=e),X=(j+.5)*bw;g+=`<circle cx="${X}" cy="${PH}" r="5.5" fill="#7c3aed"><title>Results ${e}</title></circle><text x="${X}" y="${PH+2.8}" text-anchor="middle" fill="#fff" font-size="8" font-weight="700">E</text>`});
 const y=Y(x.c);return `<svg width="${W}" height="${T}" viewBox="0 0 ${W} ${T}"><clipPath id="c${i}t${T}"><rect width="${PW}" height="${PH}"/></clipPath>${g}<rect x="${PW+2}" y="${y-7}" width="${Rr-3}" height="14" rx="2" fill="${x.ch>=0?"var(--up)":"var(--dn)"}"/><text x="${PW+2+(Rr-3)/2}" y="${y+3}" text-anchor="middle" fill="#fff" font-size="9">${f(x.c,x.c<100?1:0)}</text></svg>`}
const curList=()=>cur.startsWith("@f")?Object.keys(FL).filter(s=>FL[s]===+cur.slice(2)):(cur&&WL[cur]?WL[cur]:[]);
const fIcon=s=>{const c=FL[s];return flag(c!=null?FC[c]:"#888",c!=null,false)};
const tlN=()=>[$("tlst").value!=="any",+$("tld").value<99,+$("tlt").value>3,+$("tlv").value>0,+$("tlp").value<100,+$("tldist").value<20,+$("tldry").value<3,$("tlo").checked,$("tlu").checked].filter(Boolean).length,cpN=()=>[$("cpt").value!=="any",$("cpn").checked,$("cpu").checked].filter(Boolean).length;
const flagOf=s=>FL[s];
const flag=(col,fill,dim)=>`<svg width="14" height="16" viewBox="0 0 14 16" style="vertical-align:-2px;opacity:${dim?.35:1}"><path d="M1.5 1v14" stroke="${col}" stroke-width="1.6" stroke-linecap="round"/><path d="M1.5 1.5h10.5l-2.6 3.3 2.6 3.2H1.5z" fill="${fill?col:"none"}" stroke="${col}" stroke-width="1.2" stroke-linejoin="round"/></svg>`;
const star=s=>{const c=FL[s];return `<span data-fs="${s}" onclick="fpOpen(event,'${s}')" title="Flag" style="cursor:pointer;display:inline-flex;vertical-align:middle">${flag(c!=null?FC[c]:"#888",c!=null,false)}</span>`};
const tlTag=x=>!x.tl?"":x.tl.st==="pre"?`<span class="adr">▼ TL · <b>${f(x.tl.dist,1)}% below</b> · dry-up <b>${f(x.tl.dry,1)}x</b></span>`:`<span class="adr">▲ TL · <b>${x.tl.bd?x.tl.bd+"d ago":"today"}</b> · vol <b>${f(x.tl.bv,1)}x</b></span>`;
const cpTag=x=>x.cp?`<span class="adr">${x.cp.t==="bull"?"🔨 Hammer":"☄ Shooting star"} · ${x.cp.age?x.cp.age+"d ago":"today"}</span>`:"";
// An index built from its stocks because no official data was available.
const estTag=x=>!x.est?"":x.est===2?' <span class="adr" title="Estimated: older days are an equal-weight average of its stocks, recent days are the official index">(part est.)</span>':' <span class="adr" title="Estimated: equal-weight average of its stocks, not the official index">(est.)</span>';
const card=(x,i,W,T)=>rows
 ?`<div class="card"><div class="ch"><span>${star(x.s)} <b>${x.s}</b>${estTag(x)}<span class="adr">ADR <b>${f(x.a20)}%</b> · RS <b>${x.rs??"-"}</b></span>${tlTag(x)}${cpTag(x)}</span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div>${chart(x,i,W,T)}</div>`
 :`<div class="card"><div class="ch"><span>${star(x.s)} <b>${x.s}</b>${estTag(x)}</span><span class="${cl(x.ch)}">${f(x.c)} (${sg(x.ch)}%)</span></div><div class="sub">ADR(20D) <b>${f(x.a20)}%</b> · RS <b>${x.rs??"-"}</b></div>${x.tl?`<div class="sub">${tlTag(x)}</div>`:""}${x.cp?`<div class="sub">${cpTag(x)}</div>`:""}<div class="sub">${f(x.fh,1)}% from 52W high · vol ${f(x.vr,1)}x</div>${chart(x,i,W,T)}</div>`;
function seg(){const h=Object.keys(PER).map(k=>`<button class="${k===per?"on":""}" onclick="setP('${k}')">${k}</button>`).join("");$("pb").innerHTML=h}
function setP(p){per=p;seg();render()}
function gridUI(){let h="";for(let r=0;r<4;r++)for(let c=0;c<4;c++)h+=`<button class="gc ${rows&&c<cols&&r<rows?"on":""}" onclick="setGrid(${c+1},${r+1})"></button>`;$("gc").innerHTML=h;$("gt").textContent=rows?`${cols} × ${rows} charts per screen`:"Auto: full size";$("gb").innerHTML=GI}
function setGrid(c,r){cols=c;rows=r;$("gp").hidden=true;gridUI();sv();render()}
function toggleView(){view=view==="c"?"l":"c";render()}
function wlName(){return !cur?"All stocks":cur.startsWith("@f")?FE[+cur.slice(2)]+" "+FN[+cur.slice(2)]:cur}
function wlUI(){$("wlb").textContent=wlName()+" ▾";
 const fc=FN.map((_,i)=>Object.values(FL).filter(v=>v===i).length),it=(v,t)=>`<div class="si ${v===cur?"on":""}" data-v="${esc(v)}" onclick="pickWl(this.dataset.v)"><span>${t}</span></div>`;
 $("wmenu").innerHTML=it("","All stocks")+Object.keys(WL).map(n=>it(n,(n===PRE||n===IPO?"★ ":"")+esc(n)+" ("+WL[n].filter(s=>!s.startsWith("###")).length+")")).join("")+FN.map((n,i)=>it("@f"+i,FE[i]+" "+n+" ("+fc[i]+")")).join("")}
function pickWl(v){cur=v;closeMenus();wlUI();render()}
function toggleWlMenu(e){e.stopPropagation();const m=$("wmenu"),open=m.hidden;closeMenus();$("gp").hidden=true;m.hidden=!open;if(open)fit(m)}
function ok(){if(localStorage.signed)return true;if(parent===window)location.href="./";else parent.postMessage("login",location.origin);return false}
async function newWL(){if(!ok())return;const n=clean(await uiAsk("Watchlist name"));if(!n||n===PRE||n===IPO||n in WL)return;WL[n]=[];cur=n;sv();wlUI();render()}
async function delWL(){if(!ok())return;if(!cur||cur===PRE||cur===IPO||cur.startsWith("@f"))return;if(await uiConfirm("Delete "+cur+"?")){delete WL[cur];cur="";sv();wlUI();render()}}
let FPS="",FG=null;
function fpOpen(ev,s){ev.stopPropagation();FPS=s;const r=ev.currentTarget.getBoundingClientRect(),p=$("fpx"),H=300;
 p.style.display="block";p.style.left=Math.max(8,Math.min(r.left,innerWidth-262))+"px";
 p.style.top=(r.bottom+6+H>innerHeight?Math.max(8,r.top-H-6):r.bottom+6)+"px";
 $("fpxs").textContent=s;$("fpxw1").textContent=s;$("fpxl").innerHTML="";
 $("fpxo").onclick=()=>window.open("https://www.tradingview.com/chart/?symbol=NSE:"+(TVS[FPS]||FPS),"_blank");fpDots()}
function fpDots(){$("fpxd").innerHTML=FC.map((c,i)=>`<span class="dot${FL[FPS]===i?" sel":""}" style="background:${c}" title="${FN[i]}" onclick="fpSet(${i})"></span>`).join("")}
function updFlags(s){document.querySelectorAll('[data-fs="'+s+'"]').forEach(e=>e.innerHTML=fIcon(s))}
function keepRender(){const y=scrollY;KEEP=cardN;render();try{scrollTo(0,y)}catch(e){}}
function fpSet(i){if(!ok())return;const s=FPS;if(FL[s]===i)delete FL[s];else FL[s]=i;sv();closeFp();wlUI();if($("ff").value||cur.startsWith("@f"))keepRender();else updFlags(s)}
async function fpUnflagAll(){if(!ok())return;closeFp();if(await uiConfirm("Remove flags from all stocks?")){FL={};sv();closeFp();wlUI();keepRender()}}
function fpBuildList(){$("fpxl").innerHTML=Object.keys(WL).filter(n=>n!==IPO).map(n=>`<div class="fpx-l" data-n="${esc(n)}" onclick="fpMem(this.dataset.n)">${WL[n].includes(FPS)?"✓ ":"&nbsp;&nbsp;&nbsp;"}${esc(n)}${n===PRE?" ★":""}</div>`).join("")+`<div class="fpx-l" onclick="fpNew()">+ New list…</div>`}
function fpWatch(){if($("fpxl").innerHTML)$("fpxl").innerHTML="";else fpBuildList()}
function fpMem(n){if(!ok()){fpBuildList();return}const l=WL[n]||(WL[n]=[]),i=l.indexOf(FPS);if(i<0)l.push(FPS);else l.splice(i,1);sv();fpBuildList();wlUI();if(n===cur)keepRender()}
async function fpNew(){if(!ok())return;const s=FPS,n=clean(await uiAsk("New list name"));if(!n||n in WL)return;WL[n]=[s];sv();wlUI();if(FPS)fpBuildList()}
function closeFp(){$("fpx").style.display="none";FPS=""}
function ffUI(){$("ff").innerHTML='<option value="">All flags</option><option value="none">No flag</option>'+FE.map((e,i)=>`<option value="${i}">${e} ${FN[i]}</option>`).join("")}
function ixUI(){$("ix").innerHTML='<option value="">All indices</option>'+Object.keys(D.idx).map(n=>`<option value="${n}">${n} (${D.idx[n].length})</option>`).join("")}
const snap=()=>{const o={};NUM.forEach(id=>o[id]=$(id).value);CHK.forEach(id=>o[id]=$(id).checked);o.sec=SEC;o.gso=GSO;o.top=TOP;o.mode=MODE;o.bas=BAS;return o};
const apply=o=>{NUM.forEach(id=>setC(id,o[id]));CHK.forEach(id=>setC(id,o[id]));SEC=o.sec||"";GSO=!!o.gso;TOP=!!o.top;MODE=o.mode||"m";BAS=o.bas||"ma"};
const smOpen=()=>!$("smenu").hidden;
function scbUI(){$("scb").textContent=(CS||"Untitled screen")+(smOpen()?" ▴":" ▾")}
function toggleScrMenu(e){e.stopPropagation();const m=$("smenu"),open=m.hidden;closeMenus();$("gp").hidden=true;m.hidden=!open;if(open){scrUI();fit(m)}scbUI()}
function closeMenu(){$("smenu").hidden=true;scbUI()}
function closeMenus(){["smenu","lmenu","sortmenu","smamenu","wmenu"].forEach(i=>$(i).hidden=true);scbUI()}
function fit(m){m.style.left="0px";const r=m.getBoundingClientRect();const W=document.documentElement.clientWidth;if(r.right>W-8)m.style.left=(W-8-r.right)+"px"}
function toggleListMenu(e){e.stopPropagation();const m=$("lmenu"),open=m.hidden;closeMenus();$("gp").hidden=true;m.hidden=!open;
 if(open){m.innerHTML=`<div class="mi" onclick="closeMenus();newWL()"><span class="ic">+</span>New watchlist…</div><div class="mi" onclick="closeMenus();delWL()"><span class="ic">🗑</span>Delete watchlist${cur&&cur!==PRE&&cur!==IPO?" · "+esc(cur):""}</div>`;fit(m)}}
function sortUI(){$("sob").textContent="⇅ "+selT("so")+($("sd").value==="asc"?" ↑":" ↓")}
function sortMenuUI(){const k=$("so").value,d=$("sd").value;
 $("sortmenu").innerHTML=Array.from($("so").options).map(o=>`<div class="mi" onclick="setSort('${o.value}')"><span class="ic">${o.value===k?"✓":""}</span>${o.text}</div>`).join("")+`<div class="sec">ORDER</div><div class="mi" onclick="setSortDir('desc')"><span class="ic">${d==="desc"?"✓":""}</span>High → Low</div><div class="mi" onclick="setSortDir('asc')"><span class="ic">${d==="asc"?"✓":""}</span>Low → High</div>`}
function toggleSort(e){e.stopPropagation();const m=$("sortmenu"),open=m.hidden;closeMenus();$("gp").hidden=true;m.hidden=!open;if(open){sortMenuUI();fit(m)}}
function setSort(v){$("so").value=v;chg();sortMenuUI()}
function setSortDir(v){$("sd").value=v;chg();sortMenuUI()}
function scrUI(){$("tgas").className="sw"+(AS?" on":"");
 const names=Object.keys(SC).sort((a,b)=>(SC[b].fav-SC[a].fav)||(SC[b].last-SC[a].last));
 $("sList").innerHTML=names.map(n=>`<div class="si ${n===CS?"on":""}" data-n="${esc(n)}" onclick="loadScr(this.dataset.n)"><span>${esc(n)}</span><span class="star" onclick="event.stopPropagation();favScr(this.parentNode.dataset.n)">${SC[n].fav?"★":"☆"}</span></div>`).join("")||'<div class="mut" style="padding:6px 14px">No saved screens yet</div>'}
function putScr(n){if(!ok())return;SC[n]={v:snap(),fav:!!(SC[n]&&SC[n].fav),last:Date.now()};CS=n;sv()}
async function scrAct(a){
 if(a==="auto"){AS=!AS;if(AS&&CS)putScr(CS);sv();scrUI();return}
 if(a==="save"){if(CS)putScr(CS);else{const n=clean(await uiAsk("Screen name"));if(n&&!(n in SC))putScr(n)}}
 else if(a==="copy"){const n=clean(await uiAsk("Copy name"));if(n&&!(n in SC))putScr(n)}
 else if(a==="rename"){if(!CS)return;const n=clean(await uiAsk("New name",CS));if(n&&n!==CS&&!(n in SC)){SC[n]=SC[CS];delete SC[CS];CS=n;sv()}}
 else if(a==="new"){const n=clean(await uiAsk("New screen name"));if(!n||n in SC)return;resetF();putScr(n)}
 else if(a==="delete"){if(!CS||!await uiConfirm("Delete "+CS+"?"))return;delete SC[CS];CS="";sv()}
 closeMenu();render()}
function loadScr(n){const o=SC[n];if(!o)return;apply(o.v);CS=n;o.last=Date.now();sv();closeMenu();render()}
function favScr(n){SC[n].fav=!SC[n].fav;sv();scrUI()}
function dlCsv(){const h=["Symbol","Close","Chg%","ADR20%","RS","VolX","FromHigh%","1M%","3M%","6M%","12M%","MktCapB","TL_Stage","TL_Touches","TL_BelowLine%","TL_DryUpX","BO_DaysAgo","BO_VolX","BO_Pct","Candle","Candle_WickPct","Candle_DaysAgo","Candle_SMA"];
 const body=R.map(x=>{const t=x.tl,c=x.cp,pre=t&&t.st==="pre",brk=t&&t.st==="brk";
  return [x.s,x.c,x.ch,x.a20,x.rs,x.vr,x.fh,x.p1,x.p3,x.p6,x.p12,x.mc,
   t?(pre?"approaching":"breakout"):"",t?t.t:"",pre?t.dist:"",pre?t.dry:"",brk?t.bd:"",brk?t.bv:"",brk?t.bp:"",
   c?(c.t==="bull"?"hammer":"shooting_star"):"",c?c.wk:"",c?c.age:"",c&&c.ns?"SMA"+c.ns:""].map(v=>v==null?"":(typeof v==="number"&&!Number.isInteger(v)?+v.toFixed(2):v)).join(",")});
 const blob=new Blob([[h.join(","),...body].join("\n")],{type:"text/csv"}),a=document.createElement("a");
 a.href=URL.createObjectURL(blob);a.download=(CS||"screener")+".csv";document.body.appendChild(a);a.click();a.remove();closeMenu()}
function resetF(){MODE="m";BAS="ma";SEC="";GSO=false;TOP=false;Object.keys(DEF).forEach(id=>setC(id,DEF[id]));render()}
function resetBtn(){resetF();if(AS&&CS){SC[CS].v=snap();sv()}}
function chg(){if(AS&&CS&&SC[CS]){SC[CS].v=snap();saveSoon()}render()}
function later(){if(!rafId)rafId=requestAnimationFrame(()=>{rafId=0;render()})}
function saveSoon(){clearTimeout(svT);svT=setTimeout(sv,400)}
function paintCards(){const gr=$("gr");
 if(view!=="c"){gr.innerHTML="";return}
 const W=Math.max(120,Math.floor(((gr.clientWidth||340)-10*(cols-1))/cols)-14),avail=innerHeight-($("tbar").offsetHeight||50)-16,T=rows?Math.max(80,Math.floor((avail-10*(rows-1))/rows)-(cols>1?40:46)):240;
 gr.style.gridTemplateColumns=`repeat(${cols},minmax(0,1fr))`;
 LW=W;LT=T;cardN=Math.min(Math.max(CB,KEEP),R.length);KEEP=0;
 gr.innerHTML=R.slice(0,cardN).map((x,i)=>card(x,i,W,T)).join("");watchCharts()}
function growCards(){if(view!=="c"||cardN>=R.length||!$("bt").hidden)return;const from=cardN;cardN=Math.min(R.length,cardN+CB);
 $("gr").insertAdjacentHTML("beforeend",R.slice(from,cardN).map((x,k)=>card(x,from+k,LW,LT)).join(""));watchCharts()}
const upOK=x=>{const s50=x.m[2][x.m[2].length-1],s200=x.m[4][x.m[4].length-1];return s50!=null&&s200!=null&&x.c>s50&&s50>s200};
const NUMF=[["pc",x=>x.c],["mc",x=>x.mc],["vo",x=>x.av/1000],["to",x=>x.to],["ad",x=>x.adr],["hi",x=>x.fh==null?null:-x.fh],["vs",x=>x.vr],["rs",x=>x.rs],["p1",x=>x.p1],["p3",x=>x.p3],["p6",x=>x.p6],["p12",x=>x.p12]];
const cmpF=(v,c,a,b)=>{if(v==null)return false;const lo=Math.min(a,b),hi=Math.max(a,b);switch(c){case"above":return v>=a;case"below":return v<=a;case"between":return v>=lo&&v<=hi;case"outside":return v<lo||v>hi;case"equal":return Math.abs(v-a)<=Math.max(Math.abs(a)*0.005,1e-9)}return true};
const cmpOp=(a,op,b)=>{if(a==null||b==null)return false;if(op===">")return a>b;if(op==="<")return a<b;return Math.abs(a-b)<=0.005*Math.abs(b)};
const IDXO={10:0,20:1,50:2,150:3,200:4};
const OPV=(x,k)=>{if(k==="C")return x.c;const arr=x.m[IDXO[k]];return arr?arr[arr.length-1]:null};
const NOP={above:"≥",below:"≤",between:"–",outside:"∉",equal:"="},OPL={C:"Close",10:"SMA10",20:"SMA20",50:"SMA50",150:"SMA150",200:"SMA200"};
const selT=id=>{const el=$(id),o=el.options&&el.options[el.selectedIndex];return o?o.text:el.value};
function fbtnUI(){
 ["pc","mc","vo","to","r2","ad","hi","vs","rs","p1","p3","p6","p12"].forEach(q=>{const c=$("c_"+q).value,a=$("a_"+q).value,b=$("b_"+q).value,dv=$("d_"+q)?$("d_"+q).value:"";
  $("fb_"+q).textContent=c==="off"?"off":(dv?dv+"D ":"")+NOP[c]+" "+a+((c==="between"||c==="outside")?" – "+b:"")});
 ["ff","ix"].forEach(id=>{$("fb_"+id).textContent=selT(id)});
 $("fb_nh").textContent=$("nhk").value==="any"?"off":selT("nhk")+" · "+selT("nhd");$("fb_tl").textContent=tlN()?tlN()+" on":"off";$("fb_cp").textContent=cpN()?cpN()+" on":"off";
 [0,1,2,3,4].forEach(i=>{const on=$("stk"+i+"c").checked;$("fb_stk"+i).textContent=on?OPL[$("stk"+i+"l").value]+" "+$("stk"+i+"o").value+" "+OPL[$("stk"+i+"r").value]:"off";$("fbtn_stk"+i).className=on?"fbtn on":"fbtn"});
 document.querySelectorAll(".fbtn[id]").forEach(b=>b.classList.toggle("on",fOn(b.id.slice(5))));
}
function fOn(g){if(g==="tl")return tlN()>0;if(g==="cp")return cpN()>0;if(g==="nh")return $("nhk").value!=="any";const c=$("c_"+g);if(c)return c.value!=="off";const e=$(g);if(e)return e.type==="checkbox"?e.checked:String(e.value)!==String(DEF[g]);const k=$(g+"c");return k?k.checked:false}
const GRP={tl:["tlst","tld","tlt","tlv","tlp","tldist","tldry","tlo","tlu"],cp:["cpt","cpd","cpw","cpn","cpu"],nh:["nhk","nhd"]},GT={tl:"Trendline",cp:"Candle",nh:"52W High / Low"};
function fbtap(g){if(FG)fclose(true);const els=(GRP[g]||[g]).map(i=>document.querySelector('#fstore .fg[data-id="'+i+'"]'));if(!els[0])return;if(!GRP[g]&&els[0].dataset.k==="chk"){const c=$(g);c.checked=!c.checked;chg();return}fopen(els,$("fbtn_"+g),GT[g])}
function fopen(els,btn,t){if(FG)fclose(true);FG=els;$("fpb").className=els.length>1?"multi":"";els.forEach(e=>$("fpb").appendChild(e));$("fph").textContent=t||els[0].dataset.t;$("fpop").style.display="block";document.body.style.overflow="hidden";if(btn)placePop(btn)}
function placePop(btn){const p=$("fpop"),r=btn.getBoundingClientRect(),w=Math.min(320,innerWidth-16),below=innerHeight-r.bottom-18;
 p.style.width=w+"px";p.style.left=Math.max(8,Math.min(r.left,innerWidth-w-8))+"px";
 if(below>=220||below>=r.top-18){p.style.bottom="auto";p.style.top=(r.bottom+6)+"px";p.style.maxHeight=Math.max(140,below)+"px"}
 else{p.style.top="auto";p.style.bottom=(innerHeight-r.top+6)+"px";p.style.maxHeight=Math.max(140,r.top-18)+"px"}}
function fclose(keep){if(FG){FG.forEach(e=>$("fstore").appendChild(e));FG=null}$("fpop").style.display="none";document.body.style.overflow="";if(!keep)render()}
let BTP=252,BTD=-1,BTK="",BTS=null,BTX={},BTSECS=[];
const SECC=["#5dc1f0","#f06292","#81d88a","#efab55","#7b84e0","#f25d7a","#e1cd55","#2a9d8f","#f4695f","#8fe3d8","#e91e7a","#3f9be8","#f48fb1","#d4e157","#26c6b0","#ff8a00","#cddc39","#00e64d","#5ec8f2","#f57ca0","#8ed98b","#f0ad5a","#8a8ae0","#f55d83"];
const SHORT={"Fast Moving Consumer Goods":"FMCG","Information Technology":"I.T","Oil Gas & Consumable Fuels":"Oil & Gas","Automobile and Auto Components":"Auto","Media Entertainment & Publication":"Media","Financial Services":"Financials","Construction Materials":"Cement & Materials","Telecommunication":"Telecom"};
const secOf=x=>x.sc&&x.sc!=="nan"?(SHORT[x.sc]||x.sc):"n/a";
function btPre(x){if(x.bt)return x.bt;const d=x.d,n=d.length,cl=d.map(q=>q[3]),hh=d.map(q=>q[1]),ll=d.map(q=>q[2]),vo=d.map(q=>q[4]),op=d.map(q=>q[0]);
 const pv=new Float64Array(n+1),pr=new Float64Array(n+1),pt=new Float64Array(n+1),mxh=[],piv=[];
 for(let i=0;i<n;i++){pv[i+1]=pv[i]+vo[i];pt[i+1]=pt[i]+cl[i]*vo[i];pr[i+1]=pr[i]+hh[i]/ll[i];mxh.push(Math.max(...hh.slice(Math.max(0,i-251),i+1)));if(i>=4&&i<n-4&&hh[i]===Math.max(...hh.slice(i-4,i+5)))piv.push(i)}
 x.bt={n,cl,hh,ll,op,vo,pv,pr,pt,mxh,piv};return x.bt}
const avT=(b,t,vd)=>t+1>=vd?(b.pv[t+1]-b.pv[t+1-vd])/vd:null;
const adrT=(b,t,ad)=>t+1>=ad?((b.pr[t+1]-b.pr[t+1-ad])/ad-1)*100:null;
const toT=(b,t,k)=>t+1>=k?(b.pt[t+1]-b.pt[t+1-k])/k/1e7:null;
const vrT=(b,t)=>t>=29?b.vo[t]/((b.pv[t+1]-b.pv[t-29])/30):null;
const pT=(b,t,k)=>t>=k?(b.cl[t]/b.cl[t-k]-1)*100:null;
function cdAt(b,t){const rng=b.hh[t]-b.ll[t];if(!(rng>0))return null;const o=b.op[t],c=b.cl[t],h=b.hh[t],l=b.ll[t];
 const body=Math.abs(c-o),up=h-Math.max(o,c),lo=Math.min(o,c)-l;
 if(lo>=0.3*rng&&lo>=2*body&&up<=0.3*rng)return{t:"bull",wk:lo/rng*100};
 if(up>=0.3*rng&&up>=2*body&&lo<=0.3*rng)return{t:"bear",wk:up/rng*100};return null}
// New 52-week high / low on day t or within the `nhd` days before it.
function nhAt(x,t,nhk,nhd){const d=x.d;for(let a=0;a<=nhd;a++){const i=t-a;if(i<251)break;let hi=-1e18,lo=1e18;for(let j=i-251;j<=i;j++){if(d[j][1]>hi)hi=d[j][1];if(d[j][2]<lo)lo=d[j][2]}if((nhk!=="low"&&d[i][1]>=hi)||(nhk!=="high"&&d[i][2]<=lo))return true}return false}
// The latest hammer / shooting star in the 3 candles up to t (same as candle_pattern in Python).
function cpAt(x,b,t){for(let age=0;age<3&&t-age>=0;age++){const i=t-age,p=cdAt(b,i);if(!p)continue;
 const ns=[0,1,2].some(j=>{const m=x.m[j][i];return m!=null&&b.ll[i]<=m*1.01&&b.cl[i]>=m*0.99});return{t:p.t,wk:p.wk,age,ns}}return null}
// trendline_setup from Python, as it would have looked at the close of day t.
function tlAt(x,t){if(t===x.d.length-1)return x.tl;const b=btPre(x),h=b.hh,l=b.ll,c=b.cl,v=b.vo,n=t+1;if(n<60)return null;
 const piv=b.piv.filter(i=>i<n-4);if(piv.length<2)return null;
 const mean=(s,e)=>{let q=0;for(let i=s;i<e;i++)q+=v[i];return q/(e-s)},vlast=mean(n-30,n);let best=null,bk=null;
 for(const B of piv){if(B<n-80)continue;
  next:for(const A of piv){if(A>B-20)break;if(h[A]<=h[B])continue;
   const slope=(h[B]-h[A])/(B-A),line=i=>h[A]+slope*(i-A);let touches=0;
   for(const p of piv){if(p<A||p>B)continue;const dev=(h[p]-line(p))/line(p);if(dev>0.01)continue next;if(Math.abs(dev)<=0.01)touches++}
   if(touches<3)continue;
   for(let i=A+1;i<B;i++)if(c[i]>line(i)*1.01)continue next;
   let bd=-1;for(let i=B+1;i<n;i++)if(c[i]>line(i)*1.005){bd=i;break}
   let e;
   if(bd>=0){if(bd<n-5||c[n-1]<line(n-1)*0.99)continue;const va=mean(Math.max(0,bd-30),bd);e={st:"brk",bd:n-1-bd,bv:va>0?+(v[bd]/va).toFixed(2):0}}
   else{if(touches<4)continue;const dist=(line(n-1)-c[n-1])/line(n-1)*100;if(dist>10||dist<-1)continue;e={st:"pre",dist:+dist.toFixed(2),dry:vlast>0?+(mean(n-10,n)/vlast).toFixed(2):0}}
   if(bk&&(touches<bk[0]||(touches===bk[0]&&B-A<=bk[1])))continue;
   let top=-1e18,low=1e18;for(let i=A;i<n;i++){if(h[i]>top)top=h[i];if(l[i]<low)low=l[i]}
   best={t:touches,dp:+((top-low)/top*100).toFixed(1),...e};bk=[touches,B-A]}}
 return best}
function backtest(){
 const bk=JSON.stringify([snap(),BTP,cur,($("ff").value||cur.startsWith("@f"))?FL:null]);if(bk===BTK)return BTS;
 const g=id=>+$(id).value,NFd=NUMF.map(([id,get])=>({get,c:$("c_"+id).value,a:+$("a_"+id).value,b:+$("b_"+id).value})),
  stk=[0,1,2,3,4].map(i=>({on:$("stk"+i+"c").checked,l:$("stk"+i+"l").value,o:$("stk"+i+"o").value,r:$("stk"+i+"r").value})),
  cpt=$("cpt").value,cpw=g("cpw"),cpn=$("cpn").checked,cpu=$("cpu").checked,tlu=$("tlu").checked,
  vd=+$("d_vo").value,ad=+$("d_ad").value,td=+$("d_to").value,r2c=$("c_r2").value,r2a=+$("a_r2").value,r2b=+$("b_r2").value,r2d=+$("d_r2").value,ix=$("ix").value,ff=$("ff").value,
  curSet=new Set(curList()),useCur=cur&&!(cur===PRE&&D.irows.length),ixSet=new Set(ix&&D.idx[ix]?D.idx[ix]:[]),cpAct=cpt!=="any"||cpn||cpu,
  nhk=$("nhk").value,nhd=+$("nhd").value,cpd=+$("cpd").value,tlo=$("tlo").checked,tlst=$("tlst").value,tld=+$("tld").value,tlt=+$("tlt").value,tlv=g("tlv"),tlp=g("tlp"),tldist=g("tldist"),tldry=g("tldry"),
  tlAct=tlo||tlv>0||tlp<100||tld<99||tlt>3||tlst!=="any"||tldist<20||tldry<3;
 const sigs=[];
 for(const x of D.rows){
  if(useCur&&!curSet.has(x.s))continue;
  if(ix&&!ixSet.has(x.s))continue;
  if(ff&&!(ff==="none"?FL[x.s]==null:FL[x.s]===+ff))continue;
  if(!secOK(x))continue;
  const off=D.dates.length-x.d.length,b=btPre(x),smaAt=(k,t)=>k==="C"?b.cl[t]:(x.m[IDXO[k]][t]??null),sec=secOf(x);
  for(let t=Math.max(0,b.n-BTP);t<b.n;t++){
   const y={c:b.cl[t],mc:x.mc,av:avT(b,t,vd),adr:adrT(b,t,ad),to:toT(b,t,td),fh:(b.cl[t]/b.mxh[t]-1)*100,vr:vrT(b,t),rs:x.rs,p1:pT(b,t,21),p3:pT(b,t,63),p6:pT(b,t,126),p12:pT(b,t,252)};
   if(!NFd.every(q=>q.c==="off"||cmpF(q.get(y),q.c,q.a,q.b)))continue;
   if(r2c!=="off"){const ar=rsi2(x);let ok=false;for(let q=0;q<r2d&&t-q>=0;q++)if(cmpF(ar[t-q],r2c,r2a,r2b)){ok=true;break}if(!ok)continue}
   if(!stk.every(q=>!q.on||cmpOp(smaAt(q.l,t),q.o,smaAt(q.r,t))))continue;
   const a50=smaAt("50",t),a200=smaAt("200",t),up=a50!=null&&a200!=null&&b.cl[t]>a50&&a50>a200;
   if(tlu&&!up)continue;
   if(cpAct){const p=cpAt(x,b,t);
     if(cpt!=="any"&&(!p||p.t!==cpt||p.age>cpd||p.wk<cpw))continue;
     if(cpn&&(!p||!p.ns))continue;
     if(cpu&&!up)continue;}
   if(nhk!=="any"&&!nhAt(x,t,nhk,nhd))continue;
   if(tlAct){const q=tlAt(x,t);if(!q||(tlst!=="any"&&q.st!==tlst)||(q.st==="brk"&&(q.bd>tld||q.bv<tlv))||(q.st==="pre"&&(q.dist>tldist||q.dry>tldry))||q.dp>tlp||q.t<tlt)continue}
   sigs.push({t:t+off,s:x.s,sec});
  }
 }
 BTK=bk;BTS=sigs;return sigs}
function btTog(i){const s=BTSECS[i];BTX[s]=!BTX[s];btRender()}
function btCsv(){const n=D.dates.length,from=Math.max(0,n-BTP),rows=backtest().filter(q=>q.t>=from).map(q=>[D.dates[q.t],q.s,q.sec.replace(/,/g," ")].join(","));
 const blob=new Blob([["Date,Symbol,Sector",...rows].join("\n")],{type:"text/csv"}),a=document.createElement("a");
 a.href=URL.createObjectURL(blob);a.download="backtest.csv";document.body.appendChild(a);a.click();a.remove()}
function togBt(){closeMenus();const b=$("bt");b.hidden=!b.hidden;if(!b.hidden){$("btb").textContent="Calculating…";setTimeout(()=>{btRender();b.scrollIntoView({block:"start"})},30)}}
function mAxis(dt,X,y,end){const M=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],N=dt.length,st=[];dt.forEach((d,j)=>{if(j&&d.slice(5,7)!==dt[j-1].slice(5,7))st.push(j)});
 const t=(x,s,a)=>`<text x="${x}" y="${y}" text-anchor="${a}" class="ax">${s}</text>`,m=j=>M[+dt[j].slice(5,7)-1];
 if(st.length<2)return[0,Math.floor(N/2),N-1].map((j,k)=>t(k===2?end:X(j),+dt[j].slice(8)+" "+m(j),["start","middle","end"][k])).join("");
 let g="",lx=-99;if(X(st[0])-X(0)>=26)st.unshift(0);st.forEach(j=>{const x=X(j);if(x-lx>=21&&x<=end-18){lx=x;g+=t(x,m(j),"start")}});return g}
function btRender(){
 if(!haveAll){$("btb").textContent="Loading history…";loadAll().then(()=>{if(!$("bt").hidden)btRender()},e=>{$("btb").textContent=why(e)+" Close and open Backtest to retry."});return}
 const sigs=backtest(),n=D.dates.length,from=Math.max(0,n-BTP),tot={};
 sigs.forEach(q=>{if(q.t>=from)tot[q.sec]=(tot[q.sec]||0)+1});
 const cnt={},seen=new Set();sigs.forEach(q=>{const k=q.sec+"|"+q.s;if(q.t>=from&&!seen.has(k)){seen.add(k);cnt[q.sec]=(cnt[q.sec]||0)+1}});
 const secs=Object.keys(tot).sort((a,b)=>a==="n/a"?1:b==="n/a"?-1:tot[b]-tot[a]);BTSECS=secs;
 const col=Object.fromEntries(secs.map((s,i)=>[s,s==="n/a"?"#9aa0a8":SECC[i%SECC.length]])),per=[];
 for(let t=from;t<n;t++)per.push({});
 sigs.forEach(q=>{if(q.t>=from&&!BTX[q.sec]){const o=per[q.t-from];o[q.sec]=(o[q.sec]||0)+1}});
 const tots=per.map(o=>Object.values(o).reduce((a,b)=>a+b,0)),mx=Math.max(1,...tots),step=Math.max(1,Math.ceil(mx/4)),ym=step*Math.ceil(mx/step);
 const W=Math.max(280,$("btb").clientWidth||340),H=230,L=28,Tp=6,B=20,PW=W-L-4,PH=H-Tp-B,bw=PW/per.length,Y=v=>Tp+PH-v/ym*PH;
 let g="";
 for(let v=0;v<=ym;v+=step)g+=`<line x1="${L}" x2="${W-4}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bd)"/><text x="${L-4}" y="${Y(v)+3}" text-anchor="end" class="ax">${v}</text>`;
 per.forEach((o,i)=>{let acc=0;const x=L+i*bw,t=from+i;
  secs.forEach(s=>{const c=o[s]||0;if(!c)return;const y1=Y(acc+c),h=Y(acc)-y1;g+=`<rect x="${x+.3}" y="${y1}" width="${Math.max(.8,bw-.6)}" height="${h}" fill="${col[s]}"/>`;acc+=c});
  g+=`<rect x="${x}" y="${Tp}" width="${bw}" height="${PH}" fill="${BTD===t?"rgba(128,128,128,.25)":"transparent"}" onclick="BTD=${t};btRender()"/>`});
 g+=mAxis(D.dates.slice(from,n),i=>L+i*bw,H-5,W-4);
 const leg=secs.map((s,i)=>`<span onclick="btTog(${i})" style="display:inline-flex;align-items:center;gap:5px;margin:3px 10px 3px 0;font-size:12px;cursor:pointer;opacity:${BTX[s]?.35:1}"><i style="min-width:20px;height:18px;padding:0 4px;box-sizing:border-box;border-radius:5px;background:${col[s]};color:#000;font:600 11px/18px system-ui;font-style:normal;text-align:center;display:inline-block">${cnt[s]||0}</i>${s}</span>`).join("");
 const opt=[[5,"5 days"],[21,"1 month"],[63,"3 months"],[126,"6 months"],[252,"1 year"]].map(([v,t])=>`<option value="${v}"${v===BTP?" selected":""}>${t}</option>`).join("");
 let h=`<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;color:var(--fg)"><span style="display:flex;gap:8px;align-items:center"><b style="font-size:13px">BACKTEST HISTORY</b><select aria-label="Backtest range" onchange="BTP=+this.value;BTD=-1;btRender()">${opt}</select></span><button class="tg" onclick="btCsv()">Download csv</button></div>`;
 h+=`<div class="mut" style="margin-bottom:6px">Tap a bar to see that day's stocks. RS, market cap, sector and flags are today's values.</div><div>${leg}</div><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
 if(BTD>=0){const L2=sigs.filter(q=>q.t===BTD&&!BTX[q.sec]);
  h+=`<div style="margin-top:8px;color:var(--fg)"><b>${D.dates[BTD]}</b> · ${L2.length} stocks</div><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">`+L2.map(q=>`<span style="border:1px solid var(--bd);border-left:4px solid ${col[q.sec]};border-radius:6px;padding:3px 8px;font-size:12px;color:var(--fg)">${q.s}</span>`).join("")+`</div>`}
 $("btb").innerHTML=h}
let SEC="",GSO=false,TOP=false,MODE="m",MK=null,BAS="ma";
const LG={G:"🟢",Y:"🟡",R:"🔴"},LN={G:"GREEN LIGHT",Y:"YELLOW LIGHT",R:"RED LIGHT"},LM={G:"Trend & Momentum Favorable (Focus on Breakouts)",Y:"Choppy / Selective Environment (Trade Only Top Leading Sectors)",R:"Weak Environment (Avoid Fresh Breakouts / Sit Out)"},BENCH=["Nifty 50","Nifty Midcap 100"],WR={G:2,Y:1,R:0};
const lst=a=>a[a.length-1],stOf=p=>p>=60?"G":p>=40?"Y":"R",worst=a=>a.reduce((m,s)=>WR[s]<WR[m]?s:m,"G"),esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";"),nm=s=>esc(s.replace(/^Nifty /,"")),ab=(x,i)=>{const v=lst(x.m[i]);return v!=null&&x.c>v},AM=()=>MK[(MODE==="t"?"thm":"mac")+(BAS==="rs"?"R":"")];
function mkGrp(G,rb){const sec=Object.keys(G).filter(k=>G[k].length>=3).map(k=>{const r=G[k],n=r.length;let u20=0,u50=0,ch=0,p1=0,np=0,rs=0,nr=0,h70=0;
  r.forEach(x=>{if(ab(x,1))u20++;if(ab(x,2))u50++;ch+=x.ch||0;if(x.p1!=null){p1+=x.p1;np++}if(x.rs!=null){rs+=x.rs;nr++;if(x.rs>70)h70++}});
  const p20=u20/n*100,ar=nr?rs/nr:0;
  return{k,n,p20,p50:u50/n*100,ch:ch/n,p1:np?p1/np:0,rs:ar,p70:nr?h70/nr*100:0,st:rb?(ar>=70?"G":ar>=50?"Y":"R"):stOf(p20)}});
 sec.forEach(o=>o.sc=rb?o.rs:o.p20+2*o.p1);sec.sort((a,b)=>b.sc-a.sc);
 const st={},cnt={G:0,Y:0,R:0};sec.forEach(o=>{st[o.k]=o.st;cnt[o.st]++});
 return{sec,st,cnt,top:sec.slice(0,5).map(o=>o.k)}}
function mkCalc(){const rows=D.rows,n=rows.length||1,by={},G={},H={},mem={};let a20=0,a50=0,adv=0,dec=0;
 rows.forEach(x=>{by[x.s]=x;if(ab(x,1))a20++;if(ab(x,2))a50++;if(x.ch>0)adv++;else if(x.ch<0)dec++;const k=secOf(x);if(k!=="n/a")(G[k]||(G[k]=[])).push(x)});
 Object.keys(D.idx).filter(k=>!BENCH.includes(k)).forEach(k=>{const r=D.idx[k].map(s=>by[s]).filter(Boolean);if(r.length>=3){H[k]=r;r.forEach(x=>(mem[x.s]||(mem[x.s]=[])).push(k))}});
 const ib=D.irows.filter(x=>BENCH.includes(x.s)).map(x=>{const s20=lst(x.m[1]),s50=lst(x.m[2]);return{s:x.s,c:x.c,s20,s50,st:s50!=null&&x.c<s50?"R":s20!=null&&x.c<s20?"Y":"G"}});
 let L7=0,L7a=0;rows.forEach(x=>{if(x.rs!=null&&x.rs>=70){L7++;if(ab(x,2))L7a++}});const pl=L7?L7a/L7*100:0,regR=pl>=60?"G":pl>=40?"Y":"R";
 const p20=a20/n*100,bst=p20>=50?"G":p20>=40?"Y":"R",ist=ib.length?worst(ib.map(q=>q.st)):null;
 return{mac:mkGrp(G),thm:mkGrp(H),macR:mkGrp(G,1),thmR:mkGrp(H,1),mem,ib,p20,p50:a50/n*100,adv,dec,pl,regR,reg:ist?worst([ist,bst]):bst}}
const secOK=x=>{if(!SEC&&!GSO&&!TOP)return true;const A=AM(),ks=MODE==="t"?(MK.mem[x.s]||[]):[secOf(x)];return(!SEC||ks.includes(SEC))&&(!GSO||ks.some(k=>A.st[k]==="G"))&&(!TOP||ks.some(k=>A.top.includes(k)))};
function mkSum(){const m=MK;$("mks").innerHTML=`MA ${LG[m.reg]} <b>${LN[m.reg]}</b> · RS ${LG[m.regR]} <b>${LN[m.regR]}</b>`;$("mkbtn").innerHTML=LG[m.reg]+LG[m.regR]+" Market"}
function selSec(i){const k=AM().sec[i].k;SEC=SEC===k?"":k;chg()}
function togGso(){GSO=!GSO;chg()}
function togTop(){TOP=!TOP;chg()}
function setMode(m){MODE=m;SEC="";chg()}
function setBas(b){BAS=b;SEC="";chg()}
function mkUI(){const m=MK,A=AM(),Q=BAS==="rs",pc=v=>f(v,0)+"%",
 ib=m.ib.map(q=>`${LG[q.st]} ${q.s}: ${q.c>q.s20?">":"<"} SMA20, ${q.c>q.s50?">":"<"} SMA50`).join("<br>")||"Index data n/a",
 cs=g=>["G","Y","R"].map(s=>`${LG[s]} ${g.cnt[s]}`).join(" "),
 dA=`<div class="card" style="cursor:default;margin:6px 0"><b>MA DASHBOARD</b><div style="margin:4px 0">${LG[m.reg]} <b>${LN[m.reg]}</b>: ${LM[m.reg]}</div><div class="mut" style="color:var(--fg)">${ib}<br>&gt;SMA20: <b>${pc(m.p20)}</b> · &gt;SMA50: <b>${pc(m.p50)}</b> · Adv <b class="up">${m.adv}</b> / Dec <b class="dn">${m.dec}</b><br>Sectors: ${cs(MODE==="t"?m.thm:m.mac)}</div><details class="rules"><summary>ⓘ Rules</summary><div class="mut">Rule: index &lt; SMA50 = red, &lt; SMA20 = yellow; breadth &gt;SMA20 ≥50% green, ≥40% yellow, else red; worst wins. Sector: % stocks &gt;SMA20 ≥60 green, ≥40 yellow.</div></details></div>`,
 dR=`<div class="card" style="cursor:default;margin:6px 0"><b>RS DASHBOARD</b><div style="margin:4px 0">${LG[m.regR]} <b>${LN[m.regR]}</b>: ${LM[m.regR]}</div><div class="mut" style="color:var(--fg)">RS≥70 leaders above SMA50: <b>${pc(m.pl)}</b><br>Sectors: ${cs(MODE==="t"?m.thmR:m.macR)}</div><details class="rules"><summary>ⓘ Rules</summary><div class="mut">Rule: leaders (RS≥70) above SMA50 ≥60% green, ≥40% yellow, else red. Sector: avg RS ≥70 green, ≥50 yellow, else red.</div></details></div>`,
 cn=["G","Y","R"].map(s=>`${LG[s]} ${A.cnt[s]} (${pc(A.cnt[s]/(A.sec.length||1)*100)})`).join(" &nbsp;"),
 pill=(o,i)=>`<span class="pill${SEC===o.k?" on":""}" onclick="selSec(${i})">${LG[o.st]} <b>${nm(o.k)}</b> ${Q?f(o.rs,0):pc(o.p20)} <span>${sg(o.p1)}%</span></span>`;
 $("mkb").innerHTML=`${dA}${dR}
<div class="bar"><button class="tg${BAS==="ma"?" on":""}" onclick="setBas('ma')">MA</button><button class="tg${Q?" on":""}" onclick="setBas('rs')">RS</button><button class="tg${MODE==="m"?" on":""}" onclick="setMode('m')">Macro</button><button class="tg${MODE==="t"?" on":""}" onclick="setMode('t')">Thematic</button></div>
<div style="margin:6px 0">Sectors: ${cn}</div>
<div class="bar"><button class="tg${GSO?" on":""}" onclick="togGso()">Green Sectors Only</button><button class="tg${TOP?" on":""}" onclick="togTop()">Top 5 Only</button>${SEC?`<button class="tg" onclick="SEC='';chg()">✕ ${nm(SEC)}</button>`:""}</div>
<div class="mut" style="margin:8px 0 4px">TOP SECTORS (tap = filter)</div><div>${A.sec.slice(0,5).map(pill).join("")}</div>
<div class="tw"><table><tr><th>Sector</th><th>#</th>${Q?"<th>RS</th><th>RS&gt;70</th>":"<th>&gt;20</th><th>&gt;50</th>"}<th>1D%</th><th>1M%</th><th></th></tr>${A.sec.map((o,i)=>`<tr onclick="selSec(${i})"${SEC===o.k?' class="on"':""}><td>${nm(o.k)}</td><td>${o.n}</td>${Q?`<td>${f(o.rs,0)}</td><td>${pc(o.p70)}</td>`:`<td>${pc(o.p20)}</td><td>${pc(o.p50)}</td>`}<td class="${cl(o.ch)}">${sg(o.ch)}</td><td class="${cl(o.p1)}">${sg(o.p1)}</td><td>${LG[o.st]}</td></tr>`).join("")}</table></div><div id="rsc"></div>`;
 rsChart()}
let RSP=null,RSL=[];const RSH={};
function rsPct(){if(RSP)return RSP;const n=D.dates.length,Rw=D.rows,P=Rw.map(()=>new Array(n).fill(null)),W=[[63,.4],[126,.2],[189,.2],[252,.2]];
 for(let t=126;t<n;t++){const v=[];Rw.forEach((x,i)=>{let a=0,w=0;const u=t-(n-x.d.length);W.forEach(([k,q])=>{if(u>=k){a+=q*(x.d[u][3]/x.d[u-k][3]-1);w+=q}});if(w)v.push([a/w,i])});
  v.sort((p,q)=>p[0]-q[0]);const m=v.length;v.forEach((o,r)=>P[o[1]][t]=Math.round((r+1)/m*98+1))}
 Rw.forEach((x,i)=>{if(x.rs!=null)P[i][n-1]=x.rs});
 return RSP=P}
function rsTog(i){RSH[RSL[i].s]=!RSH[RSL[i].s];rsChart()}
function rsSet(n){for(const k in RSH)delete RSH[k];if(n)RSL.slice(n).forEach(o=>RSH[o.s]=1);rsChart()}
let CMP=null,RSI=0;
function colMap(){if(CMP)return CMP;const nms=[...new Set([...MK.macR.sec.map(o=>o.k),...MK.thmR.sec.map(o=>o.k),...D.irows.map(x=>x.s)])].sort();CMP={};nms.forEach((k,i)=>CMP[k]=`hsl(${Math.round(i*137.5)%360} 70% 50%)`);return CMP}
function rsChart(){const el=$("rsc");if(!el)return;
 if(!haveAll){el.innerHTML='<div class="mut" style="margin-top:8px">Loading sector history…</div>';loadAll().then(rsChart,e=>{const m=$("rsc");if(m)m.textContent=why(e)});return}
 const Q=BAS==="rs",A=AM(),n=D.dates.length,P=Q?rsPct():null,bs={},CM=colMap();D.rows.forEach((x,i)=>bs[x.s]=i);
 const N=Math.max(2,Math.min(nDays(),n-126)),a=n-N,W=Math.max(270,(el.clientWidth||340)-14),H=300,Rr=30,PW=W-Rr,PH=H-24,
  val=(i,t)=>{if(Q)return P[i][t];const x=D.rows[i],u=t-(n-x.d.length),s=u<0?null:x.m[1][u];return s==null?null:x.d[u][3]>s?100:0};
 const S=A.sec.map(o=>{const ids=MODE==="t"?(D.idx[o.k]||[]).map(s=>bs[s]).filter(i=>i!=null):D.rows.map((x,i)=>secOf(x)===o.k?i:-1).filter(i=>i>=0),rw=[];
  for(let t=a-4;t<n;t++){let s=0,c=0;ids.forEach(i=>{const p=val(i,t);if(p!=null){s+=p;c++}});rw.push(c?s/c:null)}
  const v=rw.slice(4).map((x,k)=>{if(Q)return x;const w=rw.slice(k,k+5).filter(q=>q!=null);return w.length?w.reduce((p,q)=>p+q,0)/w.length:null});
  return{s:o.k,v,e:v[v.length-1],c:CM[o.k]}}).filter(o=>o.e!=null).sort((p,q)=>q.e-p.e);RSL=S;if(!RSI){RSI=1;S.slice(5).forEach(o=>RSH[o.s]=1)}
 const vis=S.filter(o=>!RSH[o.s]),all=vis.flatMap(o=>o.v).filter(v=>v!=null),lo=all.length?Math.min(...all):0,hi=all.length?Math.max(...all):100,
  Y=v=>6+(hi-v)/((hi-lo)||1)*PH,X=j=>j/(N-1)*PW;let g="";
 for(let t=0;t<=4;t++){const v=lo+(hi-lo)*t/4;g+=`<line x1="0" x2="${PW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bd)" stroke-width=".5"/><text x="${PW+3}" y="${Y(v)+3}" class="ax">${f(v,0)}</text>`}
 (Q?[50,70]:[40,60]).forEach(v=>{if(v>lo&&v<hi)g+=`<line x1="0" x2="${PW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--mut)" stroke-dasharray="3 3"/><text x="2" y="${Y(v)-2}" class="ax">${v}</text>`});
 vis.forEach(o=>{g+=`<polyline points="${o.v.map((v,j)=>v==null?"":X(j).toFixed(1)+","+Y(v).toFixed(1)).filter(Boolean).join(" ")}" fill="none" stroke="${o.c}" stroke-width="1.5"/>`});
 g+=mAxis(D.dates.slice(a),X,H-4,PW);
 el.innerHTML=`<div class="card" style="cursor:default;margin-top:8px"><div class="ch"><b>${Q?"Sector RS · avg RS":"Sector MA · % above SMA20, 5D avg"} (${per})</b><span><button class="tg" onclick="rsSet(5)">Top 5</button> <button class="tg" onclick="rsSet(0)">All</button></span></div><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="ixl">${S.map((o,i)=>`<span style="opacity:${RSH[o.s]?.35:1}" onclick="rsTog(${i})"><i style="background:${o.c}"></i>${nm(o.s)} <b>${f(o.e,0)}</b></span>`).join("")}</div></div>`}
const IXC=new Map(D.irows.map((x,i)=>[x.s,`hsl(${Math.round(i*137.5)%360} 70% 50%)`])),IXH={};let IXL=[];
function ixTog(s){IXH[s]=!IXH[s];ixChart()}
function ixSet(n){for(const k in IXH)delete IXH[k];if(n)IXL.slice(n).forEach(o=>IXH[o.s]=1);ixChart()}
function ixChart(){const el=$("ixc");if(!(cur===PRE&&D.irows.length)){el.innerHTML="";return}
 const N=Math.max(2,nDays()),a=D.dates.length-N,W=Math.max(270,(el.clientWidth||340)-14),H=300,Rr=40,PW=W-Rr,PH=H-24,
  S=D.irows.map(x=>{const b=x.d[a][3],v=x.d.slice(a).map(q=>(q[3]/b-1)*100);return{s:x.s,est:x.est,v,e:v[v.length-1]}}).sort((p,q)=>q.e-p.e);IXL=S;
 const vis=S.filter(o=>!IXH[o.s]),all=vis.flatMap(o=>o.v),lo=Math.min(0,...all),hi=Math.max(0,...all),Y=v=>6+(hi-v)/((hi-lo)||1)*PH,X=j=>j/(N-1)*PW;let g="";
 for(let t=0;t<=4;t++){const v=lo+(hi-lo)*t/4;g+=`<line x1="0" x2="${PW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bd)" stroke-width=".5"/><text x="${PW+3}" y="${Y(v)+3}" class="ax">${f(v,0)}%</text>`}
 g+=`<line x1="0" x2="${PW}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--mut)" stroke-dasharray="3 3"/>`;
 vis.forEach(o=>{g+=`<polyline points="${o.v.map((v,j)=>X(j).toFixed(1)+","+Y(v).toFixed(1)).join(" ")}" fill="none" stroke="${colMap()[o.s]}" stroke-width="1.5"/>`});
 g+=mAxis(D.dates.slice(a),X,H-4,PW);
 el.innerHTML=`<div class="card" style="cursor:default"><div class="ch"><b>Sector strength · ${per} % return</b><span><button class="tg" onclick="ixSet(5)">Top 5</button> <button class="tg" onclick="ixSet(0)">All</button></span></div><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg><div class="ixl">${S.map(o=>`<span style="opacity:${IXH[o.s]?.35:1}" onclick="ixTog('${o.s}')"><i style="background:${colMap()[o.s]}"></i>${nm(o.s)}${estTag(o)} <b class="${cl(o.e)}">${sg(o.e)}%</b></span>`).join("")}</div></div>`}
const LV=v=>LOGS?Math.log(v):v;
function wkInit(){if(WD)return;WD=[];D2W=[];let lk="";D.dates.forEach(d=>{const t=Date.parse(d+"T00:00:00Z"),k=t-((new Date(t).getUTCDay()+6)%7)*864e5;if(k!==lk){WD.push(d);lk=k}else WD[WD.length-1]=d;D2W.push(WD.length-1)})}
function wv(x){if(x.w)return x.w;wkInit();const d=[],m=x.m.map(()=>[]),off=D.dates.length-x.d.length;let lw=-1;x.d.forEach((q,i)=>{const w=D2W[i+off];if(w!==lw){d.push([q[0],q[1],q[2],q[3],q[4]]);lw=w}else{const e=d[d.length-1];e[1]=Math.max(e[1],q[1]);e[2]=Math.min(e[2],q[2]);e[3]=q[3];e[4]+=q[4]}x.m.forEach((s,j)=>{m[j][d.length-1]=s[i]})});return x.w={d,m}}
function togTF(){TFW=!TFW;sv();keepRender()}
function togLog(){LOGS=!LOGS;sv();keepRender()}
function optUI(){$("tfb").textContent=TFW?"W":"D";$("lgb").textContent=LOGS?"Log":"Auto"}
function smaMenuUI(){$("smamenu").innerHTML=[5,10,20,50,200].map(n=>`<div class="mi" onclick="togSma(${n})"><span class="ic" style="color:${n===5?"#00bcd4":COL[SL.indexOf(n)]}">●</span>SMA ${n}<span class="sw${SMS[n]?" on":""}"></span></div>`).join("")+`<div class="mi" onclick="togSma('rsi')"><span class="ic" style="color:#b36bff">●</span>RSI(2)<span class="sw${SMS.rsi?" on":""}"></span></div>`}
function toggleSma(e){e.stopPropagation();const m=$("smamenu"),open=m.hidden;closeMenus();$("gp").hidden=true;m.hidden=!open;if(open){smaMenuUI();fit(m)}}
function togSma(n){SMS[n]=SMS[n]?0:1;sv();smaMenuUI();keepRender()}
const TH=(k,t)=>`<th class="srt" onclick="thSort('${k}')">${t}${$("so").value===k?($("sd").value==="asc"?" ↑":" ↓"):""}</th>`;
function thSort(k){const same=$("so").value===k;$("so").value=k;$("sd").value=same&&$("sd").value==="desc"?"asc":"desc";chg()}
function upCnt(){const q=document.querySelectorAll(view==="c"?"#gr .card":"#tb tr+tr"),h=innerHeight;let n=0;for(const e of q){if(e.getBoundingClientRect().top<h)n++;else break}$("cnt").innerHTML="<b>"+n+" / "+R.length+"</b><br>"+(cur===PRE&&D.irows.length?"indices":"stocks")}
function render(){
 const g=id=>+$(id).value,k=$("so").value,ix=$("ix").value,ff=$("ff").value,
  tlo=$("tlo").checked,tlu=$("tlu").checked,tld=+$("tld").value,tlt=+$("tlt").value,tlv=g("tlv"),tlp=g("tlp"),tlst=$("tlst").value,tldist=g("tldist"),tldry=g("tldry"),
  cpt=$("cpt").value,cpd=+$("cpd").value,cpw=g("cpw"),cpn=$("cpn").checked,cpu=$("cpu").checked,cpAct=cpt!=="any"||cpn||cpu,tlAct=tlo||tlv>0||tlp<100||tld<99||tlt>3||tlst!=="any"||tldist<20||tldry<3,
  vd=+$("d_vo").value,ad=+$("d_ad").value;
 const nhk=$("nhk").value,nhd=+$("nhd").value,r2c=$("c_r2").value,r2a=+$("a_r2").value,r2b=+$("b_r2").value,r2d=+$("d_r2").value,td=+$("d_to").value;
 const nhOK=x=>{if(nhk==="any")return true;if("nh" in x)return (nhk!=="low"&&x.nh!=null&&x.nh<=nhd)||(nhk!=="high"&&x.nl!=null&&x.nl<=nhd);return nhAt(x,x.d.length-1,nhk,nhd)};
 const r2OK=x=>{if(r2c==="off")return true;const o=rsi2(x),n=o.length;for(let q=0;q<r2d&&q<n;q++)if(cmpF(o[n-1-q],r2c,r2a,r2b))return true;return false};
 const tlOK=x=>{const t=x.tl;if(!t)return false;if(tlst!=="any"&&t.st!==tlst)return false;if(t.st==="brk"&&(t.bd>tld||t.bv<tlv))return false;if(t.st==="pre"&&(t.dist>tldist||t.dry>tldry))return false;return t.dp<=tlp&&t.t>=tlt};
 const cpOK=x=>{const p=x.cp;if(cpt!=="any"&&(!p||p.t!==cpt||p.age>cpd||p.wk<cpw))return false;if(cpn&&(!p||!p.ns))return false;return !cpu||upOK(x)};
 const NF=NUMF.map(([id,get])=>({get,c:$("c_"+id).value,a:+$("a_"+id).value,b:+$("b_"+id).value}));
 const numOK=x=>NF.every(q=>q.c==="off"||cmpF(q.get(x),q.c,q.a,q.b));
 const stkR=[0,1,2,3,4].map(i=>({on:$("stk"+i+"c").checked,l:$("stk"+i+"l").value,o:$("stk"+i+"o").value,r:$("stk"+i+"r").value}));
 const stackOK=x=>stkR.every(q=>!q.on||cmpOp(OPV(x,q.l),q.o,OPV(x,q.r)));
 const ffOK=x=>ff==="none"?FL[x.s]==null:FL[x.s]===+ff;
 if(cvd!==vd){ALL.forEach(x=>x.av=avgV(x,vd));cvd=vd}
 if(cad!==ad){ALL.forEach(x=>x.adr=adrN(x,ad));cad=ad}
 if(cto!==td){ALL.forEach(x=>x.to=toN(x,td));cto=td}
 fbtnUI();
 const curSet=new Set(curList()),ixSet=new Set(ix&&D.idx[ix]?D.idx[ix]:[]);
 const ixMode=cur===PRE&&D.irows.length>0,ipoMode=cur===IPO,dir=$("sd").value==="asc"?-1:1;
 R=ipoMode?D.ipo.map(s=>ALL.find(x=>x.s===s)).filter(x=>x&&(!ff||ffOK(x))):(ixMode?D.irows.slice():D.rows.filter(x=>numOK(x)&&stackOK(x)&&(!cur||curSet.has(x.s))&&(!ix||ixSet.has(x.s))&&(!ff||ffOK(x))&&secOK(x)&&(!tlAct||tlOK(x))&&(!tlu||upOK(x))&&(!cpAct||cpOK(x))&&nhOK(x)&&r2OK(x))).sort((a,b)=>{const p=a[k],q=b[k];if(p==null)return q==null?0:1;if(q==null)return -1;return(q-p)*dir});
 
 $("vt").textContent=view==="c"?"▦ Charts":"☰ List";
 $("twrap").style.display=view==="l"?"":"none";$("gr").style.display=view==="c"?"grid":"none";
 $("tb").innerHTML=view==="l"?"<tr><th>Symbol</th><th>Close</th>"+TH("ch","Chg%")+TH("adr","ADR%")+"<th>AvgVol</th>"+TH("vr","Vol x")+TH("rs","RS")+TH("fh","52W hi%")+TH("p1","1M%")+TH("p3","3M%")+TH("p6","6M%")+TH("p12","12M%")+TH("mc","MktCap(B)")+"</tr>"+R.map((x,i)=>`<tr><td>${star(x.s)} <b>${x.s}</b></td><td>${f(x.c)}</td><td class="${cl(x.ch)}">${f(x.ch)}</td><td>${f(x.adr)}</td><td>${kv(x.av)}</td><td>${f(x.vr,1)}</td><td>${x.rs??"-"}</td><td>${f(x.fh,1)}</td><td class="${cl(x.p1)}">${f(x.p1,1)}</td><td class="${cl(x.p3)}">${f(x.p3,1)}</td><td class="${cl(x.p6)}">${f(x.p6,1)}</td><td class="${cl(x.p12)}">${f(x.p12,1)}</td><td>${f(x.mc,1)}</td></tr>`).join(""):"";
 paintCards();ixChart();$("nores").hidden=R.length>0;
 if(!$("bt").hidden)btRender();
 if($("mk").open)mkUI();
 $("tv").value=R.map(x=>"NSE:"+(x.tv||x.s.replace(/[&-]/g,"_"))).join(",");
 if(smOpen())scrUI();
 scbUI();sortUI();upCnt();optUI()}
function cp(){const t=$("tv");t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand("copy")}}
MK=mkCalc();mkSum();
ffUI();ixUI();
gridUI();wlUI();seg();scbUI();
apply(DEF);
document.querySelectorAll("#fstore input,#fstore select").forEach(el=>{el.onchange=()=>chg();if(el.type==="range"||el.type==="number")el.oninput=later});
$("fl").ontoggle=()=>render();
$("mk").ontoggle=()=>{if($("mk").open)mkUI()};
document.addEventListener("click",e=>{if(!$("gp").hidden&&!e.composedPath().includes($("gp").parentElement))$("gp").hidden=true;["smenu","lmenu","sortmenu","smamenu","wmenu"].forEach(i=>{const m=$(i);if(!m.hidden&&!e.composedPath().includes(m.parentElement))m.hidden=true});scbUI();
 if($("fpop").style.display==="block"&&!(e.target.closest&&e.target.closest("#fpop,.fbtn")))fclose()});
document.addEventListener("click",e=>{if($("fpx").style.display==="block"&&!(e.target.closest&&e.target.closest("#fpx")))closeFp()});
let LWD=innerWidth;addEventListener("resize",()=>{if(innerWidth===LWD)return;LWD=innerWidth;clearTimeout(tm);tm=setTimeout(()=>keepRender(),200)});
if(CS&&SC[CS])apply(SC[CS].v);
ALL.forEach(x=>{x.r2v=rsi2(x)[x.d.length-1];x.a20=adrN(x,20);x.bvk=x.tl&&x.tl.st==="brk"?x.tl.bv:null;x.tdk=x.tl&&x.tl.st==="pre"?-x.tl.dist:null});
let cq=0;addEventListener("scroll",()=>{if(innerHeight+scrollY>document.documentElement.scrollHeight-500)growCards();if(!cq)cq=requestAnimationFrame(()=>{cq=0;upCnt()})},{passive:true});
addEventListener("pagehide",sv);
render();
if("serviceWorker" in navigator)navigator.serviceWorker.register("sw.js").catch(()=>{});
document.getElementById("boot").remove();
</script></body></html>"""


TAIL = 64  # candles kept in the page itself: the longest average on screen is 60 days


def last_sma(closes, n):
    """Latest value of one SMA line, summed exactly as fillM() in the page does it."""
    total, count = 0, 0
    for i, c in enumerate(closes):
        if c is not None:
            total += c
            count += 1
        if i >= n and closes[i - n] is not None:
            total -= closes[i - n]
            count -= 1
    return math.floor(total / n * 100 + 0.5) / 100 if count == n else None


def new_extreme_age(d, col, best):
    """Days since the last candle that made a 52-week high (col 1, max) or low (col 2, min), else None."""
    for i in range(len(d) - 1, 250, -1):
        if d[i][col] == best(q[col] for q in d[i - 251:i + 1]):
            return len(d) - 1 - i
    return None


def split_history(rows, folder, version):
    """Write every stock's candles to s/<symbol>.json and full.json. Returns the light rows for the page."""
    (folder / "s").mkdir(parents=True, exist_ok=True)
    light, full = [], {}
    for x in rows:
        h0, d = x["h0"], x["d"]
        full[x["s"]] = dict(h0=h0, d=d)
        (folder / "s" / f"{x['s']}.json").write_text(
            json.dumps(dict(v=version, h0=h0, d=d), separators=(",", ":")), encoding="utf-8")
        closes = h0 + [q[3] for q in d]
        y = {k: v for k, v in x.items() if k not in ("h0", "d", "m")}
        y.update(d=d[-TAIL:], m=[[last_sma(closes, n)] for n in (10, 20, 50, 150, 200)],
                 nh=new_extreme_age(d, 1, max), nl=new_extreme_age(d, 2, min), lite=1)
        light.append(y)
    (folder / "full.json").write_text(json.dumps(dict(v=version, rows=full), separators=(",", ":")), encoding="utf-8")
    return light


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
                    rr = requests.get(base + fn, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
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


def get_sectors(log=print):
    """Fill SECTORS (symbol -> NSE industry) from the broad index files. Keeps a saved copy as fallback."""
    scanner.DATA_DIR.mkdir(exist_ok=True)
    cache_file = scanner.DATA_DIR / "sectors.json"
    if cache_file.exists():
        for k, v in json.loads(cache_file.read_text()).items():
            SECTORS.setdefault(k, v)
    ok = 0
    for fn in SECTOR_FILES:
        for base in INDEX_BASES:
            try:
                rr = requests.get(base + fn, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
                rr.raise_for_status()
                df = pd.read_csv(io.StringIO(rr.text))
                df.columns = [c.strip() for c in df.columns]
                for sym, ind in zip(df["Symbol"].astype(str).str.strip(), df["Industry"].astype(str).str.strip()):
                    if ind and ind.lower() != "nan":
                        SECTORS[sym] = ind
                ok += 1
                break
            except Exception:
                continue
    cache_file.write_text(json.dumps(SECTORS))
    log(f"Sector data: {len(SECTORS)} stocks ({ok} of {len(SECTOR_FILES)} broad lists downloaded)")
    return SECTORS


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
    vlast = vol[-30:].mean()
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


def _finite(d):
    """Drop a detector result if any number in it is NaN/inf (NaN would break the page's JSON)."""
    if d is None:
        return None
    nums = [v for v in d.values() if isinstance(v, (int, float))]
    return d if all(np.isfinite(v) for v in nums) else None


def _synthetic(name, idx, by, when):
    """Equal-weight index from constituents (used when Yahoo has no data). Volume = sum."""
    parts, vols = [], []
    for s in idx.get(name, []):
        g = by.get(s + ".NS")
        if g is None:
            continue
        g = g.set_index(pd.to_datetime(g["Date"]).dt.normalize())
        g = g[~g.index.duplicated(keep="last")]
        if g.index.min() > when[0]:
            continue
        base = g["Close"].reindex(when).ffill().iloc[0]
        if not base > 0:
            continue
        parts.append(g[["Open", "High", "Low", "Close"]] / base * 100)
        vols.append(g["Volume"])
    if len(parts) < 3:
        return None
    h = pd.concat(parts).groupby(level=0).mean()
    h["Volume"] = pd.concat(vols).groupby(level=0).sum()
    return h


def splice(official, older):
    """Official candles, with the days before them filled from an estimate scaled to meet them."""
    older = older.copy()
    older.index = pd.to_datetime(older.index).tz_localize(None).normalize()
    first = official.index[0]
    if first not in older.index:
        return None
    factor = official["Close"].iloc[0] / older.at[first, "Close"]
    older = older[older.index < first][["Open", "High", "Low", "Close", "Volume"]]
    older[["Open", "High", "Low", "Close"]] *= factor
    return pd.concat([older, official])


def get_index_rows(dates, log=print, idx=None, by=None, nse=None):
    """Candle rows for the index charts of the "NSE indices (all)" list (same shape as stock rows).
    An index that fails to download is skipped, so one bad ticker never breaks the build."""
    try:
        import yfinance as yf
    except Exception as e:
        log(f"Index charts skipped (yfinance missing): {e}")
        return []
    cols = ["Open", "High", "Low", "Close", "Volume"]
    when = pd.to_datetime(dates)
    rows = []
    for name, (tv, tickers) in INDEX_TICKERS.items():
        h = (nse or {}).get(name)  # official NSE candles first, then Yahoo
        late = None
        if h is not None and h.index[0] > when[0]:  # official, but shorter than the chart
            late, h = h, None
        for tk in tickers if h is None else []:
            try:
                h = yf.Ticker(tk).history(period="3y", auto_adjust=False)
            except Exception:
                h = None
            if h is not None and len(h) >= 60:
                break
            h = None
        syn = False
        if h is None and idx and by:
            h, syn = _synthetic(name, idx, by, when), True
        est = int(syn)
        if late is not None and (h is None or syn):
            joined = None if h is None else splice(late, h)
            if joined is not None:
                h, syn, est = joined, False, 2
                log(f"  {name}: official from {late.index[0]:%d %b %Y}, estimated before that")
        if h is None:
            log(f"  {name}: no index data, skipped")
            continue
        if syn:
            log(f"  {name}: no NSE or Yahoo data, using synthetic equal-weight index")
        try:
            h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
            h = h[~h.index.duplicated(keep="last")][cols].dropna(subset=["Close"])
            smas = {n: h["Close"].rolling(n).mean().reindex(when) for n in {*scanner.SMA_LENGTHS, 10, 20, 50}}
            t = h.reindex(when).ffill()
            t["Volume"] = t["Volume"].fillna(0)
            if t[cols].isna().any().any():
                log(f"  {name}: history too short, skipped")
                continue
            c = h["Close"].to_numpy(dtype=float)
            v = h["Volume"].to_numpy(dtype=float)
            v30 = v[-31:-1].mean() if len(v) > 31 else 0
            H, Lw, Cw, Vw = (t[x].to_numpy(dtype=float) for x in ("High", "Low", "Close", "Volume"))
            Ow = t["Open"].to_numpy(dtype=float)
            s10, s20, s50 = (smas[n].to_numpy(dtype=float) for n in (10, 20, 50))

            def perf(k):
                return r((c[-1] / c[-1 - k] - 1) * 100, 1) if len(c) > k else None

            rows.append(dict(
                s=name, tv=tv, c=r(c[-1]), ch=r((c[-1] / c[-2] - 1) * 100),
                adr=r(((t["High"] / t["Low"]).tail(20).mean() - 1) * 100), mc=None,
                p1=perf(21), p3=perf(63), p6=perf(126), p12=perf(252),
                fh=r((c[-1] / h["High"].tail(252).max() - 1) * 100, 1),
                vr=r(v[-1] / v30) if v30 > 0 else None, rs=None,
                d=t[cols].round(2).values.tolist(), m=[[r(x) for x in smas[n]] for n in scanner.SMA_LENGTHS],
                tl=_finite(trendline_setup(H, Lw, Cw, Vw)),
                cp=_finite(candle_pattern(Ow, H, Lw, Cw, s10, s20, s50)), sc=None, est=est))
        except Exception as e:
            log(f"  {name}: failed ({e}), skipped")
    log(f"Index charts ready: {len(rows)} of {len(INDEX_TICKERS)}")
    return rows


def write_index_files(folder, dates, irows):
    """Daily candles for every index, so the Chart tab can open them like stocks."""
    (folder / "d").mkdir(parents=True, exist_ok=True)
    names, tv = [], {}
    for row in irows:
        bars = row.get("d") or []
        out = [[day, *q[:4], int(q[4] or 0) if len(q) > 4 else 0]
               for day, q in zip(dates[-len(bars):], bars) if q and all(v and v > 0 for v in q[:4])]
        if out:
            (folder / "d" / f"{row['s']}.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
            names.append(row["s"])
            if row.get("tv"):
                tv[row["s"]] = row["tv"]
    (folder / "indices.json").write_text(json.dumps(names), encoding="utf-8")
    (folder / "indices_tv.json").write_text(json.dumps(tv), encoding="utf-8")


def trading_calendar(frames):
    """Dates on which at least half of the already listed stocks have a candle, oldest first."""
    if not frames:
        return pd.DatetimeIndex([])
    seen = pd.concat([g["Date"] for g in frames]).value_counts().sort_index()
    listed = pd.Series([g["Date"].min() for g in frames]).value_counts().sort_index().cumsum()
    listed = listed.reindex(seen.index, method="ffill")
    return pd.DatetimeIndex(seen[seen >= 0.5 * listed].index)


def align_to_calendar(g, cal):
    """One stock on the shared calendar from its first candle on.
    A missing day becomes a flat candle at the previous close with no volume."""
    cols = ["Open", "High", "Low", "Close", "Volume"]
    g = g.dropna(subset=cols).drop_duplicates("Date", keep="last").set_index("Date")[cols]
    if g.empty:
        return g
    out = g.reindex(cal[cal >= g.index[0]])
    out["Close"] = out["Close"].ffill()
    for c in ("Open", "High", "Low"):
        out[c] = out[c].fillna(out["Close"])
    out["Volume"] = out["Volume"].fillna(0)
    return out.dropna()


def market_light(rows, irows):
    """Same rule as the Screener's MA dashboard (mkCalc), so the Swing tab shows the same colour."""
    n = len(rows) or 1

    def above(x, i):
        v = x["m"][i][-1]
        return v is not None and x["c"] > v

    p20 = 100 * sum(above(x, 1) for x in rows) / n
    p50 = 100 * sum(above(x, 2) for x in rows) / n
    states = ["G" if p20 >= 50 else "Y" if p20 >= 40 else "R"]
    for x in irows:
        if x["s"] in ("Nifty 50", "Nifty Midcap 100"):
            s20, s50 = x["m"][1][-1], x["m"][2][-1]
            states.append("R" if s50 is not None and x["c"] < s50 else "Y" if s20 is not None and x["c"] < s20 else "G")
    return dict(light=min(states, key="RYG".index), p20=round(p20), p50=round(p50))


IPO_MIN_TURNOVER = 5e7  # INR 5 Cr average daily turnover (20 days) to enter the IPO list


def narrow_band_symbols(log=print):
    """Symbols with a 5% (or 2%) daily price band, from NSE's security list."""
    names = [f"sec_list_{pd.Timestamp.today() - pd.Timedelta(days=i):%d%m%Y}.csv" for i in range(7)]
    for name in ["sec_list.csv", *names]:
        try:
            r = requests.get("https://nsearchives.nseindia.com/content/equities/" + name,
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            df.columns = [c.strip() for c in df.columns]
            band = pd.to_numeric(df["Band"], errors="coerce")  # "No Band" (F&O) stays in
            out = set(df.loc[band <= 5, "Symbol"].astype(str).str.strip())
            log(f"Price bands from {name}: {len(out)} symbols at 5% or less")
            return out
        except Exception:
            continue
    log("WARNING: price band list not available, 5% circuit stocks are NOT removed from the IPO list")
    return set()


def liquid(g):
    return (g["Close"] * g["Volume"]).tail(20).mean() >= IPO_MIN_TURNOVER


def ipo_metrics(g):
    """Latest-day numbers for a new listing, which is too short for scanner.compute_all()."""
    c, h, l, v = g["Close"], g["High"], g["Low"], g["Volume"]
    last = c.iloc[-1]
    perf = lambda n: 100 * (last / c.iloc[-n - 1] - 1) if len(c) > n else float("nan")
    avg = v.iloc[:-1].tail(30).mean()
    return {"Close": last, "Chg%": perf(1), "ADR%": 100 * ((h.tail(20) / l.tail(20)).mean() - 1),
            "AvgVol30": v.tail(30).mean(), "Perf1M%": perf(21), "Perf3M%": perf(63),
            "Perf6M%": perf(126), "Perf12M%": float("nan"), "FromHigh%": 100 * (1 - last / h.max()),
            "VolRatio": v.iloc[-1] / avg if avg > 0 else float("nan"), "RS": float("nan")}


def build_page(path="screener.html", log=print):
    prices = scanner.load_prices()
    m = scanner.compute_all(prices)
    idx = get_indices(log)
    get_sectors(log)
    idx_syms = {x for lst in idx.values() for x in lst}
    # Rows kept in the page: liquid stocks above 10 INR with ADR above 2%, plus every index member.
    # SMA, ADR, volume, RS and performance filters all run inside the page itself.
    keep = ((m["Close"] > 10) & (m["AvgVol30"] > 50_000) & (m["ADR%"] > 2.0)) | m["Symbol"].isin(idx_syms)
    loose = m[keep]
    by = {t: g.sort_values("Date") for t, g in prices.groupby("Ticker")}
    latest = prices["Date"].max()
    narrow = narrow_band_symbols(log)
    ipo = [s for s in scanner.recent_ipos() if s not in narrow and s + ".NS" in by and len(by[s + ".NS"]) >= 2
           and by[s + ".NS"]["Date"].iloc[-1] >= latest - pd.Timedelta(days=5) and liquid(by[s + ".NS"])]
    # IPO-list stocks that the screener itself does not show; kept apart from its counts and filters.
    extra = [s for s in ipo if s not in set(loose["Symbol"])]
    if extra:
        loose = pd.concat([loose, pd.DataFrame([{"Symbol": s, **ipo_metrics(by[s + ".NS"])} for s in extra])],
                          ignore_index=True)
    log(f"{len(loose)} stocks go into the page; fetching market caps (first run takes a while) ...")
    caps = scanner.get_market_caps(loose["Symbol"].tolist())
    cal = trading_calendar([by[s + ".NS"] for s in loose["Symbol"]])
    dates = [d.strftime("%Y-%m-%d") for d in cal[-VIEW:]]
    rows, errs = [], []
    result_dates = earnings.load()
    for _, x in loose.iterrows():
        g = align_to_calendar(by[x["Symbol"] + ".NS"], cal)
        t = g.tail(VIEW)  # shorter than `dates` for a new listing; the page lines it up at the end
        if len(t) < 2:
            continue
        smas = {n: g["Close"].rolling(n).mean().tail(VIEW) for n in {*scanner.SMA_LENGTHS, 10, 20, 50}}
        sm = [[r(v) for v in smas[n]] for n in scanner.SMA_LENGTHS]
        H, Lw, Cw, Vw = (t[c].to_numpy(dtype=float) for c in ("High", "Low", "Close", "Volume"))
        try:
            tl = _finite(trendline_setup(H, Lw, Cw, Vw))
        except Exception as e:  # one bad stock must not stop the daily build
            tl = None
            errs.append(f"{x['Symbol']} trendline: {e}")
        Ow = t["Open"].to_numpy(dtype=float)
        s10, s20, s50 = (smas[n].to_numpy(dtype=float) for n in (10, 20, 50))
        try:
            cp = _finite(candle_pattern(Ow, H, Lw, Cw, s10, s20, s50))
        except Exception as e:
            cp = None
            errs.append(f"{x['Symbol']} candle: {e}")
        mc = caps.get(x["Symbol"])
        h0 = [r(v) for v in g["Close"].iloc[:len(g) - len(t)].tail(199)]
        rows.append(dict(
            h0=h0, s=x["Symbol"], c=r(x["Close"]), ch=r(x["Chg%"]), adr=r(x["ADR%"]),
            mc=None if not mc else r(mc / 1e9, 1), p1=r(x["Perf1M%"], 1), p3=r(x["Perf3M%"], 1),
            p6=r(x["Perf6M%"], 1), p12=r(x["Perf12M%"], 1), fh=r(x["FromHigh%"], 1),
            vr=r(x["VolRatio"]), rs=r(x["RS"], 0),
            d=t[["Open", "High", "Low", "Close", "Volume"]].round(2).values.tolist(), m=sm, tl=tl, cp=cp, sc=SECTORS.get(x["Symbol"]), er=result_dates.get(x["Symbol"])))
    if errs:
        log(f"{len(errs)} detector errors, those stocks have no trendline/candle data. First: {errs[:3]}")
    version = f"{dates[-1] if dates else ''} {time.time_ns()}"
    rows = split_history(rows, Path(path).parent, version)
    ipo_rows = [x for x in rows if x["s"] in set(extra)]
    rows = [x for x in rows if x["s"] not in set(extra)]
    ipo_out = [s for s in ipo if s in {x["s"] for x in rows + ipo_rows}]
    present = {x["s"] for x in rows}
    idx_out = {n: [s for s in lst if s in present] for n, lst in idx.items()}
    idx_out = {n: lst for n, lst in idx_out.items() if lst}
    idx_all = sorted({s for lst in idx_out.values() for s in lst})  # preloaded "NSE indices (all)" list
    nse = nse_index.load(dates, list(INDEX_TICKERS), log) if dates else {}
    irows = get_index_rows(dates, log, idx, by, nse) if dates else []
    (scanner.DATA_DIR / "market.json").write_text(json.dumps(market_light(rows, irows)))
    html = TEMPLATE.replace("__DATE__", prices["Date"].max().strftime("%d %b %Y")).replace(
        "__DATA__", json.dumps({"v": version, "dates": dates, "rows": rows, "idx": idx_out, "idxAll": idx_all, "irows": irows,
                                "ipo": ipo_out, "ipoRows": ipo_rows},
                               separators=(",", ":")).replace("</", "<\\/"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    html = html.replace("</head>", "<style>button.on{background:linear-gradient(135deg,#4b5563,#1f2937)!important;color:#fff!important}button{font-weight:600}</style></head>", 1)
    write_index_files(Path(path).parent, dates, irows)
    Path(path).write_text(html, encoding="utf-8")
    log(f"Saved {path} ({len(html) / 1e6:.1f} MB, {len(rows)} stocks, {len(irows)} index charts)")
    return path


# ---------------------------------------------------------------- PWA (installable app)
MANIFEST = {
    "name": "NSE Screener", "short_name": "Screener", "start_url": "./", "scope": "./",
    "display": "standalone", "background_color": "#000000", "theme_color": "#000000",
    "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
              {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}],
}

SW_JS = r'''const CACHE = "screener-v8";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  // Only this site's own files. Fyers and Firebase replies are private and must never be cached.
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith(fetch(e.request).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match(e.request)));
});
'''

BG = (14, 16, 19)
GREEN, GREY = (209, 213, 219), (107, 114, 128)  # logo: two greys
LENS = (0.45, 0.45, 0.27, 0.065)  # cx, cy, radius, ring width
HANDLE = (0.64, 0.64, 0.84, 0.84, 0.04)  # x1, y1, x2, y2, half-thickness
CANDLES = [  # (cx, wick_top, wick_bot, body_top, body_bot, colour), y from top
    (0.35, 0.42, 0.58, 0.46, 0.54, GREY),
    (0.45, 0.34, 0.56, 0.38, 0.52, GREY),
    (0.55, 0.28, 0.52, 0.32, 0.46, GREEN),
]


def _icon_px(x, y, s):
    fx, fy = x / s, y / s
    cx, cy, R, w = LENS
    if abs(math.hypot(fx - cx, fy - cy) - R) <= w / 2:
        return GREEN
    ax, ay, bx, by, hw = HANDLE
    t = max(0, min(1, ((fx - ax) * (bx - ax) + (fy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
    if math.hypot(fx - (ax + t * (bx - ax)), fy - (ay + t * (by - ay))) <= hw:
        return GREEN
    for c, wt, wb, bt, bb, col in CANDLES:
        if abs(fx - c) <= 0.025 and bt <= fy <= bb:
            return col
        if abs(fx - c) <= 0.007 and wt <= fy <= wb:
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
