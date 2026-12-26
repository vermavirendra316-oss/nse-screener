// Themed popups shared by the dashboard and the Screener: dropdowns, text prompts, confirmations.
(() => {
  const BAR = "linear-gradient(100deg,#0f172a,#1e3a8a 70%,#4c1d95)", ACC = "linear-gradient(135deg,#2563eb,#6d28d9)";
  const style = document.createElement("style");
  style.textContent = `
.ui-bg{position:fixed;inset:0;z-index:100;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;padding:16px}
.ui-box{width:min(340px,100%);max-height:80dvh;display:flex;flex-direction:column;background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:14px;overflow:hidden;box-shadow:0 12px 32px rgba(0,0,0,.45);font:14px/1.4 system-ui,sans-serif}
.ui-head{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 14px;background:${BAR};color:#fff;font-weight:700}
.ui-head button{border:0;background:#ffffff26;color:#fff;border-radius:8px;min-width:32px;min-height:32px;cursor:pointer}
.ui-list{overflow:auto;padding:6px}
.ui-list button{display:block;width:100%;text-align:left;border:0;background:transparent;color:var(--fg);border-radius:8px;padding:11px 12px;font:inherit;cursor:pointer}
.ui-list button.sel{background:${ACC}!important;color:#fff!important}
.ui-body{padding:14px;overflow:auto}
.ui-body input{width:100%;box-sizing:border-box;font:16px system-ui;padding:10px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg)}
.ui-row{display:flex;justify-content:flex-end;gap:8px;margin-top:14px}
.ui-row button{border:1px solid var(--bd);background:var(--card);color:var(--fg);border-radius:99px;padding:8px 18px;font:600 14px system-ui;cursor:pointer}
.ui-row button.go{background:${ACC};color:#fff;border-color:transparent}
.smenu,.fpx,.gp,.wm,.pm,.pop{border-top:4px solid #3730a3!important}
.pop-h.pop-h.pop-h{background:${BAR}!important;color:#fff!important;border-radius:8px;padding:8px 12px!important;margin:0 6px 6px!important}
.pop-h button{color:#fff!important;background:#ffffff26!important;border:0;border-radius:8px}
#smenu::before,#lmenu::before,#sortmenu::before,#smamenu::before,#wmenu::before{display:block;margin:-2px 6px 6px;padding:8px 12px;border-radius:8px;background:${BAR};color:#fff;font-weight:700;font-size:14px}
#smenu::before{content:"Screen"}#lmenu::before{content:"Watchlist"}#sortmenu::before{content:"Sort by"}#smamenu::before{content:"Indicators"}#wmenu::before{content:"Show stocks from"}
.pop .pop-h.pop-h.pop-h{margin:0 0 10px!important}
.pop button.on,.pill.on{background:${ACC}!important;color:#fff!important;border-color:transparent!important}
.gc.on{background:${ACC}!important}
.pop input:not([type=checkbox]):not([type=radio]){background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:8px 10px;max-width:100%}
.fpx-h{background:${BAR};color:#fff!important;margin:-8px 0 0;padding:10px 12px!important}
.si.on{background:${ACC}!important;color:#fff!important}`;
  document.head.append(style);

  const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  // Where the last tap landed, so a popup can open beside that button (kept as numbers: menus close afterwards).
  let last = null;
  addEventListener("pointerdown", e => {
    const t = e.target.closest?.("button,select,input,a,label,.mi,.si,.fpx-i,.fpx-l,.wm div,.pm div,[onclick]");
    if (t && !t.closest(".ui-bg")) last = t.getBoundingClientRect();
  }, true);
  function place(bg, box, r) {
    if (!r || !(r.width || r.height)) return; // nothing to attach to: stays centred
    bg.style.background = "transparent";
    const w = Math.min(300, innerWidth - 16), below = innerHeight - r.bottom - 14, above = r.top - 14;
    Object.assign(box.style, { position: "fixed", width: w + "px", left: Math.max(8, Math.min(r.left, innerWidth - w - 8)) + "px" });
    const h = box.offsetHeight, down = h <= below || below >= above, max = Math.max(160, Math.min(down ? below : above, innerHeight * 0.8));
    let top = down ? r.bottom + 6 : r.top - 6 - Math.min(h, max);
    if (box.querySelector("input")) top = Math.min(top, innerHeight * 0.5 - h); // stay above the phone keyboard
    box.style.maxHeight = max + "px";
    box.style.top = Math.max(8, Math.min(top, innerHeight - Math.min(h, max) - 8)) + "px";
  }

  // Opens a dialog; resolves with whatever `done` receives (null when dismissed).
  function dialog(title, fill, from) {
    const rect = from?.getBoundingClientRect() ?? last;
    return new Promise(resolve => {
      const bg = make("div", "ui-bg"), box = make("div", "ui-box"), head = make("div", "ui-head"), x = make("button", "", "✕");
      const done = v => { removeEventListener("keydown", key, true); bg.remove(); resolve(v); };
      const key = e => { if (e.key === "Escape") { e.stopPropagation(); done(null); } };
      x.type = "button"; x.ariaLabel = "Close"; x.onclick = () => done(null);
      head.append(make("span", "", title), x); box.append(head); bg.append(box);
      // Keep taps inside the dialog from closing the menu or filter popup underneath.
      for (const t of ["click", "pointerdown", "mousedown"]) bg.addEventListener(t, e => e.stopPropagation());
      bg.addEventListener("click", e => { if (e.target === bg) done(null); });
      addEventListener("keydown", key, true);
      document.body.append(bg);
      fill(box, done);
      place(bg, box, rect);
      const list = box.querySelector(".ui-list"), sel = list?.querySelector(".sel");
      if (sel) list.scrollTop = sel.offsetTop - list.offsetTop - list.clientHeight / 2;
    });
  }

  const buttons = (body, okText, cancel, ok) => {
    const row = make("div", "ui-row"), no = make("button", "", "Cancel"), yes = make("button", "go", okText);
    no.type = yes.type = "button"; no.onclick = cancel; yes.onclick = ok; row.append(no, yes); body.append(row);
    return yes;
  };

  window.uiAsk = (title, value = "") => dialog(title, (box, done) => {
    const body = make("div", "ui-body"), input = make("input");
    input.value = value; input.onkeydown = e => { if (e.key === "Enter") done(input.value); };
    body.append(input); box.append(body);
    buttons(body, "OK", () => done(null), () => done(input.value));
    input.focus(); input.select();
  });

  window.uiConfirm = message => dialog("Please confirm", (box, done) => {
    const body = make("div", "ui-body"); body.append(make("div", "", message)); box.append(body);
    buttons(body, "Yes", () => done(false), () => done(true)).focus();
  }).then(Boolean);

  // Replace the phone's own dropdown with a themed list. The <select> still holds the value.
  function pick(sel) {
    if (sel.disabled || document.querySelector(".ui-list")) return;
    const title = sel.ariaLabel || sel.closest("[data-t]")?.dataset.t || "Choose";
    dialog(title, (box, done) => {
      const list = make("div", "ui-list");
      [...sel.options].forEach((o, i) => {
        const b = make("button", i === sel.selectedIndex ? "sel" : "", o.text);
        b.type = "button"; b.disabled = o.disabled; b.onclick = () => done(i); list.append(b);
      });
      box.append(list);
    }, sel).then(i => {
      if (i === null || i === sel.selectedIndex) return;
      sel.selectedIndex = i;
      sel.dispatchEvent(new Event("input", { bubbles: true }));
      sel.dispatchEvent(new Event("change", { bubbles: true }));
    });
  }
  const target = e => e.target.closest?.("select:not([multiple])");
  let moved = false, start = [0, 0];
  addEventListener("touchstart", e => { moved = false; start = [e.touches[0].clientX, e.touches[0].clientY]; }, { capture: true, passive: true });
  addEventListener("touchmove", e => { if (Math.hypot(e.touches[0].clientX - start[0], e.touches[0].clientY - start[1]) > 10) moved = true; }, { capture: true, passive: true });
  addEventListener("touchend", e => { const s = target(e); if (s && !moved) { e.preventDefault(); e.stopPropagation(); pick(s); } }, { capture: true, passive: false });
  // Desktop: block the native list on mousedown, open ours on the click so the release does not land on the backdrop.
  addEventListener("mousedown", e => { if (target(e) && e.button === 0) e.preventDefault(); }, true);
  addEventListener("click", e => { const s = target(e); if (s) { e.stopPropagation(); pick(s); } }, true);
  addEventListener("keydown", e => { const s = target(e); if (s && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pick(s); } }, true);
})();
