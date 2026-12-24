// Swing Trade tab: market light, top themes and their leading stocks.
(() => {
  const box = document.getElementById("v-swing");
  if (!box) return;
  box.classList.remove("soon");
  box.textContent = "Loading…";
  const style = document.createElement("style");
  style.textContent = "#v-swing{max-width:720px;margin:0 auto;padding:8px;font-size:12px}" +
    "#v-swing .c{background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px;margin-bottom:6px}" +
    "#v-swing summary{cursor:pointer}#v-swing table{width:100%;border-collapse:collapse;margin-top:6px}" +
    "#v-swing td,#v-swing th{padding:5px 4px;text-align:right;border-bottom:1px solid var(--bd)}" +
    "#v-swing td:first-child,#v-swing th:first-child{text-align:left}#v-swing tr[data-s]{cursor:pointer}" +
    "#v-swing button{font-size:11px;padding:2px 8px}";
  document.head.append(style);

  const dot = { G: "🟢", Y: "🟡", R: "🔴" };
  const msg = { G: "GREEN: breakouts pe focus", Y: "YELLOW: selective, sirf top themes", R: "RED: fresh breakouts avoid" };
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;");
  const sg = v => v == null ? "-" : (v >= 0 ? "+" : "") + v;

  const theme = t => `<details class="c"><summary>${dot[t.light]} <b>${esc(t.name.replace(/^Nifty /, ""))}</b> · RS ${t.rs ?? "-"} · &gt;20: ${t.p20}% · 1M ${sg(t.m1)}%</summary>` +
    (t.stocks.length
      ? "<table><tr><th>Stock</th><th>Close</th><th>Chg%</th><th>RS</th></tr>" + t.stocks.map(([s, c, ch, rs]) =>
        `<tr data-s="${esc(s)}"><td>${esc(s)}</td><td>${c}</td><td class="${ch < 0 ? "dn" : "up"}">${sg(ch)}</td><td>${rs ?? "-"}</td></tr>`).join("") + "</table>"
      : "<p>SMA50 ke upar koi stock nahi.</p>") + "</details>";

  function show(d, all) {
    box.innerHTML = `<div class="c"><b>${dot[d.light]} ${msg[d.light]}</b><br>Stocks above SMA20: <b>${d.p20}%</b> · SMA50: <b>${d.p50}%</b><br><span class="mut">Data: ${d.date}</span></div>` +
      `<p><b>${all ? "All" : "Top 5"} themes</b> <button>${all ? "Top 5" : "All"}</button></p>` +
      (all ? d.themes : d.themes.slice(0, 5)).map(theme).join("");
    box.querySelector("button").onclick = () => show(d, !all);
    box.querySelectorAll("tr[data-s]").forEach(r => r.onclick = () => {
      const q = document.getElementById("q");
      document.querySelector('#tabs [data-tab="chart"]').click();
      q.value = r.dataset.s;
      q.dispatchEvent(new Event("change"));
    });
  }

  fetch("swing.json", { cache: "no-cache" })
    .then(r => { if (!r.ok) throw 0; return r.json(); })
    .then(d => show(d, false))
    .catch(() => { box.textContent = "Swing data abhi nahi bana. Daily screener workflow run karo."; });
})();
