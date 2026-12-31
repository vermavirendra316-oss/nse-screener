// Market Breadth tab: today's numbers, history charts and last 10 days.
(() => {
  const box = document.getElementById("v-breadth");
  if (!box) return;
  box.classList.remove("soon");
  box.textContent = "Loading…";
  const style = document.createElement("style");
  // Same look as the Sector RS chart on the Screener page.
  style.textContent = "#v-breadth{width:100%;box-sizing:border-box;padding:8px;font-size:13px}" +
    "#v-breadth .c{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:6px;margin-top:8px}" +
    "#v-breadth .g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;text-align:center}" +
    "#v-breadth .ch{display:flex;justify-content:space-between;align-items:center;padding:0 3px;gap:6px}" +
    "#v-breadth .tg{min-height:34px;padding:6px 11px;font-family:inherit;font-size:14px;font-weight:500;background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px}" +
    "#v-breadth .tg.on{background:var(--fg);color:var(--bg)}" +
    "#v-breadth .hd{display:grid;grid-template-columns:1fr auto;grid-template-areas:'t p' 'c c';align-items:center;gap:6px;margin:2px 0 6px;padding:0 3px}" +
    "#v-breadth .hd b{grid-area:t;text-align:left}#v-breadth .hd .cp{grid-area:c;justify-self:center}#v-breadth .hd .pr{grid-area:p;justify-self:end}" +
    "#v-breadth .hd span span{display:flex;gap:2px}#v-breadth .hd .tg{min-height:30px;padding:4px 8px;font-size:12px}" +
    "#v-breadth.wide .hd{grid-template-columns:1fr auto 1fr;grid-template-areas:'t c p'}" +
    "#v-breadth .br{display:flex;justify-content:space-between;gap:6px;margin:2px 0 6px}#v-breadth .br span{display:flex;gap:2px}#v-breadth .br .tg{min-height:30px;padding:4px 6px;font-size:12px}#v-breadth .nm{text-align:center;font-weight:700;margin-top:4px}#v-breadth .tg:disabled{opacity:.4}" +
    "#v-breadth svg{display:block;max-width:100%}#v-breadth .ax{fill:var(--mut);font-size:9px}" +
    "#v-breadth .ixl{display:flex;flex-wrap:wrap;gap:4px 6px;margin-top:6px}" +
    "#v-breadth .ixl span{cursor:pointer;font-size:11px;border:1px solid var(--bd);border-radius:99px;padding:2px 8px;display:inline-flex;gap:5px;align-items:center}" +
    "#v-breadth .ixl i{width:8px;height:8px;border-radius:2px;display:inline-block}" +
    "#v-breadth table{width:100%;border-collapse:collapse;font-size:11px}" +
    "#v-breadth td,#v-breadth th{padding:4px 2px;text-align:right;border-bottom:1px solid var(--bd)}";
  document.head.append(style);
  const off = {};
  let data, period = 126, width = 0, smaCap = "all", adCap = "all", adN = 126;
  const CAPS = [["large", "Large"], ["mid", "Mid"], ["small", "Small"], ["all", "All"]];
  const group = (d, c) => c === "all" ? d : { ...d, ...d.caps?.[c] };
  const buttons = (list, cur, attr) => `<span>${list.map(([v, t]) => `<button class="tg${v === cur ? " on" : ""}" data-${attr}="${v}"${v !== "all" && !data.caps?.[v] ? " disabled" : ""}>${t}</button>`).join("")}</span>`;

  const head = (title, caps, periods) => `<div class="hd"><b>${title}</b><span class="cp">${caps}</span><span class="pr">${periods}</span></div>`;

  function mAxis(dt,X,y,end){const M=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],N=dt.length,st=[];dt.forEach((d,j)=>{if(j&&d.slice(5,7)!==dt[j-1].slice(5,7))st.push(j)});
   const t=(x,s,a)=>`<text x="${x}" y="${y}" text-anchor="${a}" class="ax">${s}</text>`,m=j=>M[+dt[j].slice(5,7)-1];
   if(st.length<2)return[0,Math.floor(N/2),N-1].map((j,k)=>t(k===2?end:X(j),+dt[j].slice(8)+" "+m(j),["start","middle","end"][k])).join("");
   let g="",lx=-99;if(X(st[0])-X(0)>=26)st.unshift(0);st.forEach(j=>{const x=X(j);if(x-lx>=21&&x<=end-18){lx=x;g+=t(x,m(j),"start")}});return g}

  function chart(d, n, lines, guides, bars, dec = 0) {
    const W = Math.max(270, (width || 356) - 30), H = 300, R = 30, PW = W - R, PH = H - 24, dates = d.dates.slice(-n), N = dates.length;
    const vis = lines.filter(([k]) => !off[k]), all = vis.flatMap(([k]) => d[k].slice(-n)).filter(v => v != null);
    // Bar charts: first series goes up from zero, second goes down, on one equal scale.
    const m = bars ? Math.max(1, ...vis.flatMap(([k]) => d[k].slice(-n))) : 0;
    const lo = bars ? -m : all.length ? Math.min(...all) : 0;
    const hi = bars ? m : all.length ? Math.max(...all) : 100;
    const X = i => i / Math.max(1, N - 1) * PW, Y = v => 6 + (hi - v) / ((hi - lo) || 1) * PH;
    let g = "";
    for (let t = 0; t <= 4; t++) {
      const v = lo + (hi - lo) * t / 4;
      g += `<line x1="0" x2="${PW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--bd)" stroke-width=".5"/><text x="${PW + 3}" y="${Y(v) + 3}" class="ax">${Math.abs(v).toFixed(dec)}</text>`;
    }
    guides.filter(v => v > lo && v < hi).forEach(v => g += `<line x1="0" x2="${PW}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--mut)" stroke-dasharray="3 3"/><text x="2" y="${Y(v) - 2}" class="ax">${v}</text>`);
    if (bars) {
      const step = PW / N;
      vis.forEach(([k, c]) => {
        const sign = k === lines[0][0] ? 1 : -1;
        d[k].slice(-n).forEach((v, i) => { if (v) g += `<rect x="${(i * step).toFixed(1)}" y="${Math.min(Y(0), Y(sign * v)).toFixed(1)}" width="${Math.max(1, step * .7).toFixed(1)}" height="${Math.abs(Y(sign * v) - Y(0)).toFixed(1)}" fill="${c}"/>`; });
      });
      g += `<line x1="0" x2="${PW}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--mut)"/>`;
    } else vis.forEach(([k, c]) => g += `<polyline fill="none" stroke="${c}" stroke-width="1.5" points="${d[k].slice(-n).map((v, i) => v == null ? "" : X(i).toFixed(1) + "," + Y(v).toFixed(1)).filter(Boolean).join(" ")}"/>`);
    g += mAxis(dates, bars ? i => (i + .5) * PW / N : X, H - 4, PW);
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  // A/D ratio: log scale, 10-day average, green above 1 and red below.
  function adChart(src, dates, n) {
    const W = Math.max(270, (width || 356) - 30), H = 300, R = 30, PW = W - R, PH = H - 24;
    const all = src.adr, start = Math.max(0, all.length - n), raw = all.slice(start), dt = dates.slice(-raw.length), N = raw.length;
    const avg = raw.map((_, j) => {
      const w = all.slice(Math.max(0, start + j - 9), start + j + 1).filter(v => v != null);
      return w.length === 10 ? w.reduce((a, b) => a + b, 0) / 10 : null;
    });
    const T = [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024];
    const vals = raw.filter(v => v != null).map(v => Math.max(v, 0.01));
    const lo = [...T].reverse().find(t => t <= Math.min(0.5, ...vals)) ?? T[0];
    const hi = T.find(t => t >= Math.max(2, ...vals)) ?? Math.max(...vals);
    const X = j => j / Math.max(1, N - 1) * PW;
    const Y = v => 6 + Math.log(hi / Math.min(hi, Math.max(v, lo))) / Math.log(hi / lo) * PH;
    const pts = a => a.map((v, j) => v == null ? "" : X(j).toFixed(1) + "," + Y(v).toFixed(1)).filter(Boolean);
    const line = pts(raw), one = Y(1).toFixed(1);
    let g = "";
    T.filter(t => t >= lo && t <= hi).forEach(t => g += `<line x1="0" x2="${PW}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--bd)" stroke-width=".5"/><text x="${PW + 3}" y="${Y(t) + 3}" class="ax">${t}</text>`);
    if (line.length) {
      const area = `${line[0].split(",")[0]},${one} ${line.join(" ")} ${line[line.length - 1].split(",")[0]},${one}`;
      g += `<clipPath id="adUp"><rect x="0" y="0" width="${PW}" height="${one}"/></clipPath><clipPath id="adDn"><rect x="0" y="${one}" width="${PW}" height="${H - one}"/></clipPath>` +
        `<polygon points="${area}" fill="#26a69a" fill-opacity=".3" clip-path="url(#adUp)"/><polygon points="${area}" fill="#ef5350" fill-opacity=".3" clip-path="url(#adDn)"/>`;
    }
    g += `<line x1="0" x2="${PW}" y1="${one}" y2="${one}" stroke="var(--mut)" stroke-dasharray="3 3"/>` +
      `<polyline fill="none" stroke="#7e57c2" stroke-opacity=".55" stroke-width="1" points="${line.join(" ")}"/>` +
      `<polyline fill="none" stroke="var(--fg)" stroke-width="2" points="${pts(avg).join(" ")}"/>` +
      `<line class="cur" y1="6" y2="${PH + 6}" stroke="var(--mut)" visibility="hidden"/>` + mAxis(dt, X, H - 4, PW);
    const info = j => `${dt[j]} · A/D ${raw[j] ?? "-"} · 10D ${avg[j] == null ? "-" : avg[j].toFixed(2)}` +
      (src.adv ? ` · Adv ${src.adv[start + j]} · Dec ${src.dec[start + j]}` : "");
    return { info, PW, N, X, svg: `<svg class="adsvg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="touch-action:pan-y">${g}</svg>` };
  }

  function show(d, n) {
    const i = d.dates.length - 1;
    const cell = (label, v, cls = "") => `<div>${label}<br><b class="${cls}">${v ?? "-"}</b></div>`;
    data = d; period = n;
    const periods = [[63, "3M"], [126, "6M"], [252, "1Y"]], name = periods.find(p => p[0] === n)[1];
    const periodBtns = (list, cur, attr) => `<span>${list.map(([v, t]) => `<button class="tg${v === cur ? " on" : ""}" data-${attr}="${v}">${t}</button>`).join("")}</span>`;
    const card = (title, lines, guides, bars, caps, src = d) => {
      const legend = lines.map(([k, c, t]) => `<span data-k="${k}" style="opacity:${off[k] ? .35 : 1}"><i style="background:${c}"></i>${t} <b>${src[k][i] ?? "-"}</b></span>`).join("");
      const plot = chart(src, n, lines, guides, bars);
      return `<div class="c">` + (caps
        ? head(`${title} (${name})`, caps, periodBtns(periods, n, "n")) + plot
        : `<div class="ch"><b>${title} (${name})</b>${periodBtns(periods, n, "n")}</div>${plot}`) + `<div class="ixl">${legend}</div></div>`;
    };
    let ad = null;
    const adCard = () => {
      // Cap groups use only their own counts, never the All-stocks ones.
      const src = adCap === "all" ? d : d.caps?.[adCap] || {}, adName = adN === 63 ? "3M" : adN === 126 ? "6M" : "1Y";
      ad = src.adr ? adChart(src, d.dates, adN) : null;
      return `<div class="c">` + head(`Advance / Decline ratio (${adName})`, buttons(CAPS, adCap, "ac"), periodBtns([[63, "3M"], [126, "6M"], [252, "1Y"]], adN, "n2")) +
        (ad ? `<div class="mut">Thin: daily · Thick: 10-day average</div>${ad.svg}<div class="mut adtip" style="text-align:center">Touch the chart for details</div>` : `<div class="mut">Run the Daily screener workflow.</div>`) +
        (ad ? `<div class="nm">Latest: <span>${src.adr[src.adr.length - 1] ?? "-"}</span> (${d.dates[i]})</div>` : "") + `</div>`;
    };
    let table = "<tr><th>Date</th><th>Adv</th><th>Dec</th><th>+4%</th><th>-4%</th><th>NH</th><th>NL</th><th>&gt;20</th></tr>";
    for (let j = i; j > Math.max(-1, i - 10); j--)
      table += `<tr><td>${d.dates[j].slice(5)}</td>` + ["adv", "dec", "up4", "dn4", "nh", "nl", "p20"].map(k => `<td>${d[k][j] ?? "-"}</td>`).join("") + "</tr>";
    box.classList.toggle("wide", box.clientWidth >= 700);
    box.innerHTML = `<div class="c g">${cell("&gt;SMA20 %", d.p20[i])}${cell("&gt;SMA50 %", d.p50[i])}${cell("&gt;SMA200 %", d.p200[i])}` +
      `${cell("Adv / Dec", d.adv[i] + " / " + d.dec[i])}${cell("52W High", d.nh[i], "up")}${cell("52W Low", d.nl[i], "dn")}</div>` +
      `<div class="mut">${d.stocks} liquid stocks</div>` +
      card("% above SMA", [["p20", "#26a69a", "SMA20"], ["p50", "#2962ff", "SMA50"], ["p200", "#f0a020", "SMA200"]], [20, 50, 80], false, buttons(CAPS, smaCap, "sc"), group(d, smaCap)) +
      adCard() +
      card("52W Highs vs Lows", [["nh", "#26a69a", "High"], ["nl", "#ef5350", "Low"]], [], true) +
      card("4% movers", [["up4", "#26a69a", "Up"], ["dn4", "#ef5350", "Down"]], [], true) +
      `<div class="c"><table>${table}</table></div>`;
    const svg = box.querySelector(".adsvg");
    if (svg) svg.onpointerdown = svg.onpointermove = e => {
      const r = svg.getBoundingClientRect(), x = (e.clientX - r.left) * svg.viewBox.baseVal.width / r.width;
      const j = Math.max(0, Math.min(ad.N - 1, Math.round(x / ad.PW * (ad.N - 1)))), cur = svg.querySelector(".cur");
      cur.setAttribute("x1", ad.X(j)); cur.setAttribute("x2", ad.X(j)); cur.setAttribute("visibility", "visible");
      box.querySelector(".adtip").textContent = ad.info(j);
    };
    box.querySelectorAll("[data-sc]").forEach(b => b.onclick = () => { smaCap = b.dataset.sc; show(d, n); });
    box.querySelectorAll("[data-ac]").forEach(b => b.onclick = () => { adCap = b.dataset.ac; show(d, n); });
    box.querySelectorAll("[data-n2]").forEach(b => b.onclick = () => { adN = +b.dataset.n2; show(d, n); });
    box.querySelectorAll("[data-n]").forEach(b => b.onclick = () => show(d, +b.dataset.n));
    box.querySelectorAll("[data-k]").forEach(e => e.onclick = () => { off[e.dataset.k] = !off[e.dataset.k]; show(d, n); });
  }

  // Redraw at the real width once the tab becomes visible, and after rotation.
  new ResizeObserver(() => {
    const w = box.clientWidth;
    if (w && w !== width) { width = w; if (data) show(data, period); }
  }).observe(box);

  fetch("breadth.json", { cache: "no-cache" })
    .then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(d => show(d, 126))
    .catch(() => { box.textContent = "Breadth data is not ready yet. Run the Daily screener workflow."; });
})();
