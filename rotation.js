// Sector Rotation tab: quadrant map vs Nifty 500, with trails.
(() => {
  const box = document.getElementById("v-rotation");
  if (!box) return;
  box.classList.remove("soon");
  box.textContent = "Loading…";
  const style = document.createElement("style");
  style.textContent = "#v-rotation{width:100%;max-width:720px;box-sizing:border-box;margin:0 auto;padding:8px;font-size:12px}" +
    "#v-rotation .c{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:8px;margin-bottom:8px;min-width:0}" +
    "#v-rotation svg{width:100%;height:auto;display:block}#v-rotation .bar{display:flex;align-items:center;gap:8px;margin-bottom:6px}" +
    "#v-rotation .bar b{font-size:14px;margin-right:auto}#v-rotation input[type=number]{width:44px}" +
    "#v-rotation button{font:inherit;padding:4px 8px;border:1px solid var(--bd);border-radius:99px;background:var(--card);color:var(--fg)}" +
    "#v-rotation button.on{background:var(--fg);color:var(--bg)}#v-rotation .f{display:flex;gap:4px;flex-wrap:wrap;margin-bottom:6px}";
  document.head.append(style);

  const COL = { Leading: "#26a69a", Improving: "#2962ff", Weakening: "#f0a020", Lagging: "#ef5350" };
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  const short = n => esc(n.replace(/^Nifty /, ""));
  const sg = v => v == null ? "-" : (v >= 0 ? "+" : "") + v;

  // Smooth curve through the weekly points.
  const curve = p => p.map((q, i) => {
    if (!i) return `M${q[0]} ${q[1]}`;
    const a = p[i - 2] || p[i - 1], b = p[i - 1], d = p[i + 1] || q;
    return `C${b[0] + (q[0] - a[0]) / 6} ${b[1] + (q[1] - a[1]) / 6} ${q[0] - (d[0] - b[0]) / 6} ${q[1] - (d[1] - b[1]) / 6} ${q[0]} ${q[1]}`;
  }).join("");

  function map(list, pick, weeks, back, every) {
    const W = 340, H = 460, L = 24, B = 26, PW = W - L - 4, PH = H - B - 4;
    const win = s => s.trail.slice(-(weeks + 1));
    const shown = s => { const t = win(s); return t.slice(0, Math.max(1, t.length - back)); };
    const pts = list.flatMap(s => every || s.name === pick ? win(s) : [[s.x, s.y]]);
    // Fit the axes to the data; 100 stays visible.
    const range = i => {
      const v = pts.map(p => p[i]), lo = Math.min(-1, ...v), hi = Math.max(1, ...v), pad = (hi - lo) * .08;
      return [lo - pad, hi + pad];
    };
    const [x0, x1] = range(0), [y0, y1] = range(1);
    const X = v => L + (v - x0) / (x1 - x0) * PW, Y = v => 4 + (y1 - v) / (y1 - y0) * PH;
    const inX = v => Math.max(L, Math.min(L + PW, v)), inY = v => Math.max(4, Math.min(4 + PH, v));
    const cx = X(0), cy = Y(0), text = (x, y, t, a, more = "") => `<text x="${x}" y="${y}" text-anchor="${a}" ${more}>${t}</text>`;
    const zx = inX(cx), zy = inY(cy);
    let g = [["Improving", L, 4, zx - L, zy - 4], ["Leading", zx, 4, L + PW - zx, zy - 4], ["Lagging", L, zy, zx - L, 4 + PH - zy], ["Weakening", zx, zy, L + PW - zx, 4 + PH - zy]]
      .map(([q, x, y, w, h]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${COL[q]}" fill-opacity=".14"/>`).join("");
    const step = span => [0.5, 1, 2, 5, 10, 20].find(v => span / v <= 7) || 50;
    for (const [lo, hi, i] of [[x0, x1, 0], [y0, y1, 1]]) {
      const d = step(hi - lo);
      for (let v = Math.ceil(lo / d) * d; v <= hi; v += d) {
        g += i ? `<path d="M${L} ${Y(v)}h${PW}" stroke="var(--mut)" opacity="${v ? .18 : .8}"/>` + text(L - 3, Y(v) + 3, 100 + v, "end", 'font-size="8" fill="var(--mut)"')
          : `<path d="M${X(v)} 4v${PH}" stroke="var(--mut)" opacity="${v ? .18 : .8}"/>` + text(X(v), H - B + 11, 100 + v, "middle", 'font-size="8" fill="var(--mut)"');
      }
    }
    g += text(L + PW / 2, H - 3, "RS-Ratio (vs Nifty 500)", "middle", 'font-size="9" fill="var(--mut)"') +
      text(9, 4 + PH / 2, "RS-Momentum", "middle", `font-size="9" fill="var(--mut)" transform="rotate(-90 9 ${4 + PH / 2})"`);
    [["Improving", L + 4, 15, "start"], ["Leading", W - 8, 15, "end"], ["Lagging", L + 4, H - B - 6, "start"], ["Weakening", W - 8, H - B - 6, "end"]]
      .forEach(([q, x, y, a]) => g += text(x, y, q, a, `font-size="11" font-weight="700" fill="${COL[q]}"`));
    const all = list.map(s => {
      const p = shown(s), last = p[p.length - 1] || [s.x, s.y];
      const quad = last[0] >= 0 ? (last[1] >= 0 ? "Leading" : "Weakening") : (last[1] >= 0 ? "Improving" : "Lagging");
      return { s, p: p.map(q => [X(q[0]), Y(q[1])]), x: X(last[0]), y: Y(last[1]), col: COL[quad] };
    });
    const items = all.filter(o => o.x >= L && o.x <= L + PW && o.y >= 4 && o.y <= 4 + PH);
    const used = [[L, 4, L + 60, 18], [W - 56, 4, W, 18], [L, H - B - 17, L + 52, H - B], [W - 70, H - B - 17, W, H - B],
      ...items.map(o => [o.x - 5, o.y - 5, o.x + 5, o.y + 5])];
    const free = b => b[0] >= L && b[2] <= W && b[1] >= 0 && b[3] <= H - B && !used.some(u => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1]);
    const place = (x, y, w) => {
      for (let d = 0; d <= 120; d += 5) for (const dy of d ? [-d, d] : [0]) for (const left of x > cx ? [x + 7, x - 7 - w] : [x - 7 - w, x + 7]) {
        const b = [left, y + dy - 6, left + w, y + dy + 5];
        if (free(b)) return b;
      }
      return [x + 7, y - 6, x + 7 + w, y + 5];
    };
    g += `<clipPath id="rotClip"><rect x="${L}" y="4" width="${PW}" height="${PH}"/></clipPath>` + items.sort((a, b) => (a.s.name === pick) - (b.s.name === pick)).map(o => {
      const name = short(o.s.name), on = o.s.name === pick, b = place(o.x, o.y, name.replace(/&amp;/g, "&").length * 6.1);
      used.push(b);
      const my2 = (b[1] + b[3]) / 2, near = b[0] > o.x ? b[0] : b[2];
      const lead = Math.abs(my2 - o.y) > 7 ? `<path d="M${o.x} ${o.y}L${near} ${my2}" stroke="${o.col}" opacity=".5" fill="none"/>` : "";
      const tail = every || on ? `<g clip-path="url(#rotClip)"><path d="${curve(o.p)}" fill="none" stroke="${o.col}" stroke-width="${on ? 2.6 : 1.4}"/>` +
        o.p.slice(0, -1).map(q => `<circle cx="${q[0]}" cy="${q[1]}" r="${on ? 2.6 : 1.7}" fill="${o.col}"/>`).join("") + "</g>" : "";
      return `<g data-p="${esc(o.s.name)}" style="cursor:pointer" opacity="${pick && !on ? 0.2 : 1}">${tail}${lead}<circle cx="${o.x}" cy="${o.y}" r="5" fill="${o.col}"/>` +
        text(b[0], my2 + 3.5, name, "start", 'font-size="9.5" fill="var(--fg)"') + "</g>";
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}">${g}</svg>`;
  }

  const st = { pick: "", trails: false, weeks: 3, back: 0 };
  function show(d) {
    const list = d.sectors;
    const max = Math.max(0, ...d.sectors.map(s => s.trail.length - 1));
    box.innerHTML = `<div class="c m"><div class="bar"><b>Sector rotation</b><label><input type="checkbox" data-t${st.trails ? " checked" : ""}> All trails</label>` +
      `<input type="number" data-w min="1" max="${max}" value="${st.weeks}"> wk</div>` +
      map(list, st.pick, st.weeks, st.back, st.trails) +
      `<span class="mut">Tap a dot to highlight its path. Data: ${esc(d.date)}</span></div>`;
    const on = (q, ev, f) => box.querySelectorAll(q).forEach(e => e[ev] = () => f(e));
    on("[data-t]", "onchange", e => { st.trails = e.checked; show(d); });
    on("[data-w]", "onchange", e => { st.weeks = Math.max(1, Math.min(max, +e.value || 3)); show(d); });
    on("[data-p]", "onclick", g => { st.pick = g.dataset.p === st.pick ? "" : g.dataset.p; show(d); });
  }

  fetch("rotation.json", { cache: "no-cache" })
    .then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(show)
    .catch(() => { box.textContent = "Rotation data is not ready yet. Run the Daily screener workflow."; });
})();
