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

  function map(list) {
    const W = 340, H = 300, pts = list.flatMap(s => s.trail);
    const mx = Math.max(1, ...pts.map(p => Math.abs(p[0]))) * 1.15, my = Math.max(1, ...pts.map(p => Math.abs(p[1]))) * 1.15;
    const X = v => W / 2 + v / mx * W / 2, Y = v => H / 2 - v / my * H / 2;
    const label = (x, y, t, a) => `<text x="${x}" y="${y}" text-anchor="${a}" font-size="11" font-weight="600" fill="${COL[t]}">${t}</text>`;
    return `<svg viewBox="0 0 ${W} ${H}"><path d="M0 ${H / 2}H${W}M${W / 2} 0V${H}" stroke="var(--bd)"/>` +
      label(W - 4, 12, "Leading", "end") + label(4, 12, "Improving", "start") + label(W - 4, H - 4, "Weakening", "end") + label(4, H - 4, "Lagging", "start") +
      list.map(s => {
        const [x, y] = [X(s.x), Y(s.y)];
        return `<polyline points="${s.trail.map(p => X(p[0]) + "," + Y(p[1])).join(" ")}" fill="none" stroke="${COL[s.quad]}" opacity=".5"/>` +
          `<circle cx="${x}" cy="${y}" r="4" fill="${COL[s.quad]}"/><text x="${x > W - 70 ? x - 6 : x + 6}" y="${y + 3}" text-anchor="${x > W - 70 ? "end" : "start"}" font-size="9" fill="var(--fg)">${short(s.name)}</text>`;
      }).join("") + "</svg>";
  }

  const row = s => `<details class="c"><summary><b style="color:${COL[s.quad]}">●</b> <b>${short(s.name)}</b> · ${s.quad} · 1W ${sg(s.w1)}% · 1M ${sg(s.m1)}% · 3M ${sg(s.m3)}%</summary><table>` +
    s.top.map(([n, c, m]) => `<tr data-s="${esc(n)}"><td>${esc(n)}</td><td>${c}</td><td class="${m < 0 ? "dn" : "up"}">1M ${sg(m)}%</td></tr>`).join("") + "</table></details>";

  function show(d, all, quad) {
    const list = quad ? d.sectors.filter(s => s.quad === quad) : d.sectors;
    box.innerHTML = `<div class="c">${map(all || quad ? list : list.slice(0, 8))}<span class="mut">Right = market se strong, upar = momentum badh raha. Line = 4 weeks. Data: ${esc(d.date)}</span></div><p>` +
      `<button data-all>${all ? "Map: Top 8" : "Map: All"}</button> ` +
      Object.keys(COL).map(q => `<button data-q="${q}" style="color:${COL[q]}">${q === quad ? "✓ " : ""}${q} ${d.sectors.filter(s => s.quad === q).length}</button>`).join(" ") +
      "</p>" + list.map(row).join("");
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
    .catch(() => { box.textContent = "Rotation data abhi nahi bana. Daily screener workflow run karo."; });
})();
