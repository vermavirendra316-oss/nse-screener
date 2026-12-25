// Market Breadth tab: today's numbers, history charts and last 10 days.
(() => {
  const box = document.getElementById("v-breadth");
  if (!box) return;
  box.classList.remove("soon");
  box.textContent = "Loading…";
  const style = document.createElement("style");
  style.textContent = "#v-breadth{max-width:720px;margin:0 auto;padding:8px;font-size:12px}" +
    "#v-breadth .c{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px;margin-bottom:6px}" +
    "#v-breadth .g{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;text-align:center}" +
    "#v-breadth svg{width:100%;height:auto;display:block}#v-breadth table{width:100%;border-collapse:collapse;font-size:11px}" +
    "#v-breadth td,#v-breadth th{padding:4px 2px;text-align:right;border-bottom:1px solid var(--bd)}" +
    "#v-breadth button{font-size:11px;padding:2px 8px}";
  document.head.append(style);

  function chart(d, n, lines, guides) {
    const W = 340, H = 150, P = 26, dates = d.dates.slice(-n);
    const all = lines.flatMap(([k]) => d[k].slice(-n)).filter(v => v != null);
    const lo = Math.min(0, ...all), hi = Math.max(1, ...all);
    const X = i => i / Math.max(1, dates.length - 1) * (W - P), Y = v => 6 + (hi - v) / (hi - lo) * (H - 22);
    const text = (x, y, t, a = "start") => `<text x="${x}" y="${y}" text-anchor="${a}" font-size="9" fill="var(--mut)">${t}</text>`;
    return `<svg viewBox="0 0 ${W} ${H}">` +
      guides.filter(v => v >= lo && v <= hi).map(v => `<path d="M0 ${Y(v)}H${W - P}" stroke="var(--mut)" stroke-dasharray="3 3" opacity=".6"/>` + text(W - P + 3, Y(v) + 3, v)).join("") +
      lines.map(([k, c]) => `<polyline fill="none" stroke="${c}" stroke-width="1.4" points="${d[k].slice(-n).map((v, i) => v == null ? "" : X(i).toFixed(1) + "," + Y(v).toFixed(1)).join(" ")}"/>`).join("") +
      text(0, H - 2, dates[0]) + text(W - P, H - 2, dates[dates.length - 1], "end") + "</svg>";
  }

  function show(d, n) {
    const i = d.dates.length - 1;
    const cell = (label, v, cls = "") => `<div>${label}<br><b class="${cls}">${v ?? "-"}</b></div>`;
    const card = (title, lines, guides) => `<div class="c"><b>${title}</b> ${lines.map(([, c, t]) => `<span style="color:${c}">● ${t}</span>`).join(" ")}${chart(d, n, lines, guides)}</div>`;
    let table = "<tr><th>Date</th><th>Adv</th><th>Dec</th><th>+4%</th><th>-4%</th><th>NH</th><th>NL</th><th>&gt;20</th></tr>";
    for (let j = i; j > Math.max(-1, i - 10); j--)
      table += `<tr><td>${d.dates[j].slice(5)}</td>` + ["adv", "dec", "up4", "dn4", "nh", "nl", "p20"].map(k => `<td>${d[k][j] ?? "-"}</td>`).join("") + "</tr>";
    box.innerHTML = `<div class="c g">${cell("&gt;SMA20 %", d.p20[i])}${cell("&gt;SMA50 %", d.p50[i])}${cell("&gt;SMA200 %", d.p200[i])}` +
      `${cell("Adv / Dec", d.adv[i] + " / " + d.dec[i])}${cell("52W High", d.nh[i], "up")}${cell("52W Low", d.nl[i], "dn")}</div>` +
      `<p>${[[63, "3M"], [126, "6M"], [252, "1Y"]].map(([v, t]) => `<button data-n="${v}">${v === n ? "✓ " : ""}${t}</button>`).join(" ")} <span class="mut">${d.stocks} liquid stocks</span></p>` +
      card("% above SMA", [["p20", "#26a69a", "20"], ["p50", "#2962ff", "50"], ["p200", "#f0a020", "200"]], [20, 50, 80]) +
      card("52W Highs vs Lows", [["nh", "#26a69a", "High"], ["nl", "#ef5350", "Low"]], []) +
      card("4% movers", [["up4", "#26a69a", "Up"], ["dn4", "#ef5350", "Down"]], []) +
      `<div class="c"><table>${table}</table></div>`;
    box.querySelectorAll("[data-n]").forEach(b => b.onclick = () => show(d, +b.dataset.n));
  }

  fetch("breadth.json", { cache: "no-cache" })
    .then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(d => show(d, 126))
    .catch(() => { box.textContent = "Breadth data is not ready yet. Run the Daily screener workflow."; });
})();
