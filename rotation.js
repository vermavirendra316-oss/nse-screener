// Sector Rotation tab: quadrant map (vs market), sector table and top stocks.
(() => {
  const box = document.getElementById("v-rotation");
  if (!box) return;
  box.classList.remove("soon");
  box.textContent = "Loading…";
  const style = document.createElement("style");
  style.textContent = "#v-rotation{max-width:720px;margin:0 auto;padding:8px;font-size:12px}" +
    "#v-rotation .c{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px;margin-bottom:6px}" +
    "#v-rotation svg{width:100%;height:auto;display:block}#v-rotation summary{cursor:pointer}" +
    "#v-rotation table{width:100%;border-collapse:collapse;margin-top:6px}" +
    "#v-rotation td{padding:5px 4px;text-align:right;border-bottom:1px solid var(--bd)}" +
    "#v-rotation td:first-child{text-align:left}#v-rotation tr[data-s]{cursor:pointer}" +
    "#v-rotation button{font-size:11px;padding:2px 8px}";
  document.head.append(style);

  const COL = { Leading: "#26a69a", Improving: "#2962ff", Weakening: "#f0a020", Lagging: "#ef5350" };
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  const short = n => esc(n.replace(/^Nifty /, ""));
  const sg = v => v == null ? "-" : (v >= 0 ? "+" : "") + v;

  function map(list, pick) {
    const W = 340, H = 340, pts = list.flatMap(s => [...(s.name === pick ? s.trail : []), [s.x, s.y]]);
    const span = i => { const v = [0, ...pts.map(p => p[i])], lo = Math.min(...v), hi = Math.max(...v), m = (hi - lo || 1) * 0.12; return [lo - m, hi + m]; };
    const [x0, x1] = span(0), [y0, y1] = span(1);
    const X = v => (v - x0) / (x1 - x0) * W, Y = v => H - (v - y0) / (y1 - y0) * H;
    const label = (x, y, t, a) => `<text x="${x}" y="${y}" text-anchor="${a}" font-size="11" font-weight="700" fill="${COL[t]}">${t}</text>`;
    let last = [-99, -99];
    return `<svg viewBox="0 0 ${W} ${H}"><path d="M0 ${Y(0)}H${W}M${X(0)} 0V${H}" stroke="var(--bd)"/>` +
      label(W - 4, 12, "Leading", "end") + label(4, 12, "Improving", "start") + label(W - 4, H - 4, "Weakening", "end") + label(4, H - 4, "Lagging", "start") +
      [...list].sort((a, b) => b.y - a.y).map(s => {
        const x = X(s.x), y = Y(s.y), end = x > W * 0.6, side = end ? 1 : 0;
        // Push a label down when the previous one on the same side is too close.
        const ty = Math.max(y + 3, last[side] + 11); last[side] = ty;
        const trail = s.name === pick ? `<polyline points="${s.trail.map(p => X(p[0]) + "," + Y(p[1])).join(" ")}" fill="none" stroke="${COL[s.quad]}" stroke-width="2"/>` : "";
        return `<g data-p="${esc(s.name)}" style="cursor:pointer" opacity="${pick && s.name !== pick ? 0.35 : 1}">${trail}<circle cx="${x}" cy="${y}" r="5" fill="${COL[s.quad]}"/>` +
          `<text x="${end ? x - 8 : x + 8}" y="${ty}" text-anchor="${end ? "end" : "start"}" font-size="10" fill="var(--fg)">${short(s.name)}</text></g>`;
      }).join("") + "</svg>";
  }

  const row = s => `<details class="c"><summary><b style="color:${COL[s.quad]}">●</b> <b>${short(s.name)}</b> · ${s.quad} · 1W ${sg(s.w1)}% · 1M ${sg(s.m1)}% · 3M ${sg(s.m3)}%</summary><table>` +
    s.top.map(([n, c, m]) => `<tr data-s="${esc(n)}"><td>${esc(n)}</td><td>${c}</td><td class="${m < 0 ? "dn" : "up"}">1M ${sg(m)}%</td></tr>`).join("") + "</table></details>";

  function show(d, all, quad, pick) {
    const list = quad ? d.sectors.filter(s => s.quad === quad) : d.sectors;
    box.innerHTML = `<div class="c">${map(all || quad ? list : list.slice(0, 8), pick)}<span class="mut">Right = stronger than the market, up = momentum rising. Tap a dot to see its 4-week path. Data: ${esc(d.date)}</span></div><p>` +
      `<button data-all>${all ? "Map: Top 8" : "Map: All"}</button> ` +
      Object.keys(COL).map(q => `<button data-q="${q}" style="color:${COL[q]}">${q === quad ? "✓ " : ""}${q} ${d.sectors.filter(s => s.quad === q).length}</button>`).join(" ") +
      "</p>" + list.map(row).join("");
    box.querySelectorAll("[data-p]").forEach(g => g.onclick = () => show(d, all, quad, g.dataset.p === pick ? "" : g.dataset.p));
    box.querySelector("[data-all]").onclick = () => show(d, !all, quad);
    box.querySelectorAll("[data-q]").forEach(b => b.onclick = () => show(d, all, b.dataset.q === quad ? "" : b.dataset.q));
    box.querySelectorAll("tr[data-s]").forEach(r => r.onclick = () => {
      const q = document.getElementById("q");
      document.querySelector('#tabs [data-tab="chart"]').click();
      q.value = r.dataset.s;
      q.dispatchEvent(new Event("change"));
    });
  }

  fetch("rotation.json", { cache: "no-cache" })
    .then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(d => show(d, false, ""))
    .catch(() => { box.textContent = "Rotation data is not ready yet. Run the Daily screener workflow."; });
})();
