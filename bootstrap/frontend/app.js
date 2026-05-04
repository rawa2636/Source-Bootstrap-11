/* ═══ XAU/USD Intelligence Terminal — 2026 ═══ */

const priceHistory = [];
const MAX_HIST = 60;
const MAX_NEWS_ITEMS = 50;
let prevPrice    = null;
let activeFilter = "all";
let lastData     = null;

let ws           = null;
let wsRetryDelay = 2000;
let wsConnected  = false;
let pollFallback = null;

// ── Clock ──
function updateClock() {
  document.getElementById("clock").textContent =
    new Date().toUTCString().slice(17, 25) + " UTC";
}
setInterval(updateClock, 1000);
updateClock();

// ── WebSocket ──
function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(proto + "://" + location.host + "/live");

  ws.onopen = () => {
    wsConnected  = true;
    wsRetryDelay = 2000;
    setWsStatus(true);
    clearInterval(pollFallback);
    pollFallback = null;
    document.getElementById("status-msg").textContent = "WebSocket stream active";
  };

  ws.onmessage = (event) => {
    try {
      lastData = JSON.parse(event.data);
      render(lastData);
      setLive(true);
      document.getElementById("last-update").textContent =
        "Live · " + new Date().toLocaleTimeString();
      document.getElementById("status-msg").textContent =
        `${lastData.news_count} articles · 3-model consensus · ${lastData.market?.source || "—"}`;
    } catch (_) {}
  };

  ws.onclose = () => {
    wsConnected  = false;
    wsRetryDelay = Math.min(wsRetryDelay * 1.5, 30000);
    setWsStatus(false);
    setLive(false);
    setTimeout(connectWS, wsRetryDelay);
    if (!pollFallback) {
      pollFallback = setInterval(httpFallback, 8000);
      httpFallback();
    }
  };

  ws.onerror = () => ws.close();
}

async function httpFallback() {
  if (wsConnected) { clearInterval(pollFallback); pollFallback = null; return; }
  try {
    const res  = await fetch("/intelligence");
    if (!res.ok) throw new Error(res.status);
    lastData = await res.json();
    render(lastData);
    setLive(true);
    document.getElementById("last-update").textContent =
      "Polling · " + new Date().toLocaleTimeString();
  } catch (_) {
    setLive(false);
    document.getElementById("status-msg").textContent = "Reconnecting…";
  }
}

function setWsStatus(on) {
  document.getElementById("ws-dot").className  = "ws-dot"  + (on ? " on" : "");
  document.getElementById("ws-label").textContent = on ? "WS ●" : "WS ○";
}

// ── Main render ──
function render(data) {
  const { signal, market, levels, news, sentiment, correlation, timing, traps, divergence, macro, cot } = data;
  renderHeader(signal, market);
  renderSignalCard(signal);
  renderDrivers(signal);
  renderLearningState(signal);
  renderTradeLevels(signal);
  renderZones(signal);
  renderWeights(signal);
  renderMarketStats(market, sentiment, correlation);
  renderPrice(market, levels);
  renderLiquidity(levels, market.xauusd);
  renderFibonacci(levels, market.xauusd);
  renderPivots(levels);
  renderTiming(timing);
  renderTraps(traps, signal);
  renderDivergence(divergence);
  renderNews(news);
  renderMacro(macro, signal);
  renderCOT(cot);
  updateStatusBar(news, data);
}

// ── Macro Pillars (v3.3 / v3.4) ──
function renderMacro(macro, signal) {
  if (!macro) return;
  const setVal = (id, v, digits) => {
    const el = document.getElementById(id); if (!el) return;
    el.textContent = (v == null || isNaN(v)) ? "—" : Number(v).toFixed(digits);
  };
  const setChg = (id, chg, suffix) => {
    const el = document.getElementById(id); if (!el) return;
    el.classList.remove("up","down");
    if (chg == null || isNaN(chg)) { el.textContent = "—"; return; }
    const sign = chg >= 0 ? "+" : "";
    el.textContent = sign + Number(chg).toFixed(2) + (suffix || "");
    el.classList.add(chg >= 0 ? "up" : "down");
  };
  const dxy  = macro?.dxy_yahoo || macro?.dxy;
  const tnx  = macro?.yield_10y || macro?.tnx;
  const gold = macro?.gold_ohlc || macro?.gold;
  setVal("m-dxy-val", dxy?.value, 2);
  setChg("m-dxy-chg", dxy?.change_pct != null ? dxy.change_pct * 100 : null, "%");
  setVal("m-tnx-val", tnx?.value, 2);
  setChg("m-tnx-chg", tnx?.change_pct != null ? tnx.change_pct * 100 : null, "%");
  setVal("m-vix-val", macro?.vix?.value, 2);
  setChg("m-vix-chg", macro?.vix?.change_pct != null ? macro.vix.change_pct * 100 : null, "%");
  const atrPctRaw = gold?.atr14_pct;
  const atrPct = atrPctRaw != null ? atrPctRaw * 100 : null;
  const atrEl = document.getElementById("m-atr-val");
  if (atrEl) atrEl.textContent = atrPct != null ? atrPct.toFixed(2) + "%" : "—";
  const srcEl = document.getElementById("m-atr-src");
  if (srcEl) srcEl.textContent = gold?.symbol || gold?.source || "—";

  const yieldTag = document.getElementById("m-yield-sig");
  if (yieldTag) {
    const yChgRaw = tnx?.change_pct;
    const yChg = yChgRaw != null ? yChgRaw * 100 : null;
    let cls = "neutral", txt = "Yield: flat";
    if (yChg != null) {
      if (yChg <= -0.5)      { cls = "bullish"; txt = "Yield: dropping (gold +)"; }
      else if (yChg >= 0.5)  { cls = "bearish"; txt = "Yield: rising (gold −)"; }
    }
    yieldTag.className = "m-tag " + cls;
    yieldTag.textContent = txt;
  }
  const riskTag = document.getElementById("m-risk-reg");
  if (riskTag) {
    const vix = macro?.vix?.value;
    let cls = "neutral", txt = "Risk: balanced";
    if (vix != null) {
      if (vix >= 25)      { cls = "risk-off"; txt = "Risk-OFF (VIX " + vix.toFixed(1) + ")"; }
      else if (vix <= 15) { cls = "risk-on";  txt = "Risk-ON (VIX " + vix.toFixed(1) + ")"; }
      else                { txt = "Neutral (VIX " + vix.toFixed(1) + ")"; }
    }
    riskTag.className = "m-tag " + cls;
    riskTag.textContent = txt;
  }

  const contribEl = document.getElementById("macro-contrib");
  if (contribEl) {
    const contrib = signal?.macro_contribution;
    if (contrib != null && !isNaN(contrib)) {
      const sign = contrib >= 0 ? "+" : "";
      contribEl.textContent = sign + (contrib * 100).toFixed(0) + "% to score";
      contribEl.style.display = "inline-block";
    } else {
      contribEl.style.display = "none";
    }
  }
}

// ── COT Smart Money (v3.3) ──
function renderCOT(cot) {
  if (!cot) return;
  const date = document.getElementById("cot-date");
  if (date) date.textContent = cot.report_date ? "Report " + cot.report_date : "—";

  const tilt = document.getElementById("cot-tilt");
  if (tilt) {
    const t = (cot.speculator_tilt || cot.tilt || "NEUTRAL").toString().toUpperCase();
    tilt.textContent = t.replace(/_/g, " ");
    tilt.className = "cot-tilt-badge " + t.toLowerCase().replace(/_/g, "-");
  }
  const fmtNet = (n) => n == null ? "—" : (n >= 0 ? "+" : "") + Number(n).toLocaleString();
  const setNet = (id, n) => {
    const el = document.getElementById(id); if (!el) return;
    el.textContent = fmtNet(n);
    el.classList.remove("pos","neg");
    if (n != null) el.classList.add(n >= 0 ? "pos" : "neg");
  };
  setNet("cot-spec-net", cot?.large_specs?.net);
  setNet("cot-comm-net", cot?.commercials?.net);

  const setBars = (longId, shortId, longN, shortN) => {
    const tot = (longN || 0) + (shortN || 0);
    const lEl = document.getElementById(longId);
    const sEl = document.getElementById(shortId);
    if (!tot || !lEl || !sEl) {
      if (lEl) lEl.style.width = "50%";
      if (sEl) sEl.style.width = "50%";
      return;
    }
    lEl.style.width = ((longN  / tot) * 100).toFixed(1) + "%";
    sEl.style.width = ((shortN / tot) * 100).toFixed(1) + "%";
  };
  setBars("cot-spec-long-bar", "cot-spec-short-bar",
          cot?.large_specs?.long, cot?.large_specs?.short);
  setBars("cot-comm-long-bar", "cot-comm-short-bar",
          cot?.commercials?.long, cot?.commercials?.short);

  const interp = document.getElementById("cot-interp");
  if (interp) interp.textContent = cot.interpretation || "—";
}

// ── Header ──
function renderHeader(signal, market) {
  const price = market?.xauusd || 0;
  const dir   = signal?.direction || "WAIT";

  document.getElementById("h-price").textContent = price ? "$" + fmt(price) : "—";

  const change = prevPrice && price
    ? ((price - prevPrice) / prevPrice * 100).toFixed(3) : null;
  const chEl = document.getElementById("h-change");
  if (change !== null) {
    const up = parseFloat(change) >= 0;
    chEl.textContent = (up ? "▲" : "▼") + " " + Math.abs(change) + "%";
    chEl.className   = "ticker-change " + (up ? "up" : "down");
  }

  const badge = document.getElementById("h-signal-badge");
  badge.className = "signal-badge " + dir;
  document.getElementById("h-dir").textContent = dir;
}

// ── Signal Card ──
function renderSignalCard(signal) {
  const dir   = signal?.direction || "WAIT";
  const conf  = signal?.confidence || 0;
  const score = signal?.score || 0;

  const dirEl = document.getElementById("direction");
  dirEl.textContent = dir;
  dirEl.className   = "direction-display " + dir;

  document.getElementById("conf-bar").style.width      = (conf * 100) + "%";
  document.getElementById("conf-bar").style.background = dirColor(dir);
  document.getElementById("conf-val").textContent      = (conf * 100).toFixed(0) + "%";

  const circ   = 201.1;
  const offset = circ - (Math.abs(score) * circ);
  const ring   = document.getElementById("ring-fill");
  ring.style.strokeDashoffset = offset;
  ring.style.stroke           = dirColor(dir);
  document.getElementById("ring-val").textContent = score.toFixed(2);
}

// ── PRE-MOVE TIMING (header pill only) ──
function renderTiming(timing) {
  if (!timing) return;
  const state = timing.state || "CALM";
  const pill  = document.getElementById("timing-pill");
  if (pill) {
    pill.className = "timing-pill " + state;
    const tpState = document.getElementById("tp-state");
    const tpDot   = document.getElementById("tp-dot");
    if (tpState) tpState.textContent = state;
    if (tpDot)   tpDot.className     = "tp-dot " + state;
  }
}

// ── SMART MONEY RADAR ──
function renderSmartMoney(sm) {
  if (!sm) return;

  const bias  = sm.bias  || "NEUTRAL";
  const state = sm.state || "CALM";
  const energy = sm.energy || 0;

  // Bias badge
  const badge = document.getElementById("sm-bias-badge");
  if (badge) { badge.textContent = bias; badge.className = "sm-bias-badge " + bias; }

  // Card state glow
  const card = document.getElementById("sm-card");
  if (card) card.className = "card sm-card " + state;

  // 3 metrics
  const flowEl = document.getElementById("sm-flow");
  if (flowEl) { flowEl.textContent = sm.institutional_flow || "—"; flowEl.className = "sm-metric-val " + (sm.institutional_flow || "NEUTRAL"); }
  setEl("sm-liquidity",  sm.liquidity_status || "—");
  setEl("sm-vol-delta",  sm.volume_delta     || "—");

  // Sweep banner
  const banner = document.getElementById("sm-sweep-banner");
  if (banner) {
    if (sm.sweep_detected) {
      banner.style.display = "";
      banner.className = "sm-sweep-banner " + (sm.sweep_direction || "");
      setEl("sm-sweep-icon",  sm.sweep_direction === "BULLISH" ? "🐂" : "🐻");
      setEl("sm-sweep-text",  (sm.sweep_type || "SWEEP").replace(/_/g, " "));
      setEl("sm-sweep-level", sm.sweep_level ? "$" + fmt(sm.sweep_level) : "");
    } else {
      banner.style.display = "none";
    }
  }

  // COT row
  setEl("sm-cot-bias", sm.cot_bias || "—");
  const alignEl = document.getElementById("sm-cot-align");
  if (alignEl) {
    alignEl.textContent = sm.cot_alignment || "";
    alignEl.className   = "sm-cot-align " + (sm.cot_alignment || "");
  }
  const obTag = document.getElementById("sm-ob-tag");
  if (obTag) obTag.style.display = sm.order_block_active ? "" : "none";

  // Signal list
  const sigList = document.getElementById("sm-signals-list");
  if (sigList) {
    const sigs = sm.signals || [];
    if (sigs.length === 0) {
      sigList.innerHTML = '<div class="sm-signal-empty">Scanning for institutional footprints…</div>';
    } else {
      sigList.innerHTML = sigs.map(s => {
        const isBull = /bullish|accumul|buyers|COT.*LONG|delta POS|absorbed|demand/i.test(s) || s.startsWith("✓");
        const isBear = /bearish|distrib|sellers|short|SELL|delta NEG|rejected|supply|⚠/i.test(s);
        const cls = isBull ? "bull" : isBear ? "bear" : "";
        return `<div class="sm-signal-item ${cls}"><span class="sm-sig-dot"></span>${esc(s)}</div>`;
      }).join("");
    }
  }

  // Pressure bar
  const pct  = Math.round(energy * 100);
  const fill = document.getElementById("sm-strength-fill");
  if (fill) {
    fill.style.width = pct + "%";
    fill.className   = "sm-strength-fill " + state;
  }
  setEl("sm-strength-pct", pct + "%");
}

// ── TRAP & LIQUIDITY DETECTOR ──
function renderTraps(traps, signal) {
  if (!traps) return;

  const { danger, score, alerts, summary, traps: trapList } = traps;

  // Danger badge
  const badge = document.getElementById("trap-danger");
  badge.textContent = danger;
  badge.className   = "trap-danger-badge " + danger;

  // Card glow
  document.getElementById("trap-card").className =
    "card trap-card " + danger;

  // Summary
  document.getElementById("trap-summary").textContent = summary;

  // Alert list
  const alertEl = document.getElementById("trap-alerts");
  if (!trapList || trapList.length === 0) {
    alertEl.innerHTML = `<div class="trap-empty">✓ No structural traps detected</div>`;
    return;
  }

  alertEl.innerHTML = trapList.map(t => {
    const sev = (t.severity || "LOW").toLowerCase();
    const icon = t.type === "STOP_HUNT"       ? "🎯"
               : t.type === "FAKE_MOVE"        ? "🚨"
               : t.type === "VOLATILITY_SPIKE" ? "⚡"
               : t.type === "LIQUIDITY_VACUUM" ? "🕳️"
               : t.type === "PIVOT_MAGNET"     ? "🧲"
               : "⚠";
    return `
      <div class="trap-item ${sev}">
        <div class="trap-item-top">
          <span class="trap-icon">${icon}</span>
          <span class="trap-type">${t.type.replace(/_/g, " ")}</span>
          <span class="trap-sev ${sev}">${t.severity}</span>
          ${t.distance ? `<span class="trap-dist">${t.distance}</span>` : ""}
        </div>
        <div class="trap-msg">${esc(t.message)}</div>
      </div>`;
  }).join("");
}

// ── Market Intent Drivers ──
function renderDrivers(signal) {
  const drivers = signal?.drivers || [];
  const dir = signal?.direction || "WAIT";
  document.getElementById("drivers-count").textContent = drivers.length ? `(${drivers.length})` : "";
  const el = document.getElementById("drivers-list");
  if (!drivers.length) {
    el.innerHTML = `<div class="driver-loading">No signal drivers available</div>`;
    return;
  }
  el.innerHTML = drivers.map(d => `
    <div class="driver-item ${dir}">
      <span class="driver-bullet">›</span>
      <span class="driver-text">${esc(d)}</span>
    </div>`).join("");
}

// ── Learning State ──
function renderLearningState(signal) {
  const ls = signal?.learning_state;
  if (!ls) return;
  const acc  = ls.accuracy || 0;
  const total = ls.total || 0;
  document.getElementById("acc-bar").style.width =
    (acc * 100) + "%";
  document.getElementById("acc-bar").style.background =
    acc >= 0.65 ? "var(--buy)" : acc >= 0.45 ? "var(--gold)" : "var(--sell)";
  document.getElementById("acc-val").textContent =
    total > 0 ? (acc * 100).toFixed(1) + "%" : "No data";
  document.getElementById("acc-total").textContent =
    total > 0 ? `${ls.correct}/${total}` : "—";
  const lastEl = document.getElementById("acc-last");
  const lr = ls.last_result;
  lastEl.textContent = !lr ? "—" : lr === "correct" ? "✓ Correct" : "✗ Incorrect";
  lastEl.className   = "learn-val" + (!lr ? "" : lr === "correct" ? " correct" : " incorrect");
}

// ── Trade Levels — unified from decision execution (mode-aware) ──
function renderTradeLevels(signal) {
  // Decision execution is mode-aware (SL/TP calibrated to LONG/DAILY/MID/SCALP)
  const exec = _decisionCache?.execution;
  const action = exec?.action || signal?.direction || "WAIT";

  const entry  = exec?.entry      || signal?.entry;
  const sl     = exec?.stop_loss  || signal?.stop_loss;
  const tps    = (exec?.take_profits?.length ? exec.take_profits : null)
                 || signal?.take_profit || [];
  const rr     = exec?.rr_1       || signal?.risk_reward;
  const mode   = _decisionCache?.active_mode || _activeMode || "D1";

  setEl("tl-entry", entry ? "$" + fmt(entry) : "—");
  setEl("tl-sl",    sl    ? "$" + fmt(sl)    : "—");
  setEl("tl-tp1",   tps[0] ? "$" + fmt(tps[0]) : "—");
  setEl("tl-tp2",   tps[1] ? "$" + fmt(tps[1]) : "—");
  setEl("tl-tp3",   tps[2] ? "$" + fmt(tps[2]) : "—");
  setEl("rr-val",   rr != null ? rr + " : 1" : "— : 1");

  // Color SL/TP labels by action direction
  const slEl = document.getElementById("tl-sl");
  if (slEl) slEl.style.color = action === "BUY" ? "#ff7b8a" : action === "SELL" ? "#00d084" : "";

  // Show mode tag next to entry if available
  const entryEl = document.getElementById("tl-entry");
  if (entryEl && mode) entryEl.title = "Mode: " + mode;
}

// ── Zone Confidence (Entry / TP1 / TP2 / TP3 — locks at >= 90%) ──
function renderZones(signal) {
  const z = signal?.zones;
  const dir = signal?.direction || "WAIT";
  const lock = z?.lock_threshold ?? 0.90;
  const wait = !z || dir === "WAIT";

  ["entry", "tp1", "tp2", "tp3"].forEach((key) => {
    const v       = wait ? 0 : (z[key] || 0);
    const decided = !wait && z.decided && z.decided[key] === true;
    const pct     = Math.round(v * 100);

    const fill   = document.getElementById(`zm-${key}-fill`);
    const pctEl  = document.getElementById(`zm-${key}-pct`);
    const stat   = document.getElementById(`zm-${key}-status`);
    const zone   = document.getElementById(`zone-${key}`);
    if (!fill || !pctEl || !stat || !zone) return;

    fill.style.width = pct + "%";
    pctEl.textContent = wait ? "—%" : pct + "%";

    // Color by tier: red <40, amber 40-69, blue 70-89, green-gold ≥90
    fill.className = "zm-fill " + (
      wait        ? "wait" :
      decided     ? "locked" :
      pct >= 70   ? "high" :
      pct >= 40   ? "warm" : "cool"
    );

    // Status label
    if (wait) {
      stat.textContent = "STAND BY";
      stat.className   = "zm-status wait";
    } else if (decided) {
      stat.textContent = "● DECIDED · محسوم";
      stat.className   = "zm-status locked";
    } else if (pct >= 70) {
      stat.textContent = `${Math.round((lock*100) - pct)}% to lock`;
      stat.className   = "zm-status near";
    } else if (pct >= 40) {
      stat.textContent = "Building";
      stat.className   = "zm-status warm";
    } else {
      stat.textContent = "Forming";
      stat.className   = "zm-status cool";
    }

    // Card glow
    zone.className = "trade-zone" + (decided ? " locked" : "") + (wait ? " wait" : "");
  });
}

// ── Weights ──
function renderWeights(signal) {
  const w = signal?.weights_used || {};
  document.getElementById("weights-list").innerHTML =
    Object.entries(w).map(([k, v]) => `
      <div class="w-row">
        <span class="w-key">${k}</span>
        <div class="w-track"><div class="w-fill" style="width:${(v*100).toFixed(1)}%"></div></div>
        <span class="w-pct">${(v*100).toFixed(1)}%</span>
      </div>`).join("");
}

// ── Market Stats ──
function renderMarketStats(market, sentiment, correlation) {
  setEl("sc-vol", market?.volatility != null
    ? (market.volatility * 100).toFixed(1) + "%" : "—");
  const usdWeak = correlation?.usd_weakness === 1;
  const usdEl = document.getElementById("sc-usd");
  usdEl.textContent = usdWeak ? "YES" : "NO";
  usdEl.className   = "sc-val " + (usdWeak ? "yes" : "no");
  const label = sentiment?.label || "neutral";
  const sEl   = document.getElementById("sc-sent");
  sEl.textContent = label.charAt(0).toUpperCase() + label.slice(1);
  sEl.className   = "sc-val " + label;
  document.getElementById("sc-src").textContent = market?.source || "—";
}

// ── Price + Sparkline ──
function renderPrice(market, levels) {
  const price = market?.xauusd || 0;
  if (price > 0) {
    priceHistory.push(price);
    if (priceHistory.length > MAX_HIST) priceHistory.shift();
  }
  document.getElementById("price-main").textContent  = price ? "$" + fmt(price) : "—";
  document.getElementById("price-source").textContent = market?.source || "—";
  document.getElementById("daily-range").textContent  =
    levels?.daily_range_est ? "±$" + fmt(levels.daily_range_est) : "—";
  drawSparkline(price);
  prevPrice = price || prevPrice;
}

function drawSparkline(currentPrice) {
  const canvas = document.getElementById("sparkline");
  const ctx    = canvas.getContext("2d");
  canvas.width  = canvas.offsetWidth * window.devicePixelRatio;
  canvas.height = 60 * window.devicePixelRatio;
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
  const W = canvas.offsetWidth, H = 60;
  ctx.clearRect(0, 0, W, H);
  if (priceHistory.length < 2) return;
  const mn  = Math.min(...priceHistory);
  const mx  = Math.max(...priceHistory);
  const rng = mx - mn || 1;
  const pad = 6;
  const pts = priceHistory.map((p, i) => ({
    x: (i / (priceHistory.length - 1)) * (W - pad * 2) + pad,
    y: H - pad - ((p - mn) / rng) * (H - pad * 2),
  }));
  const isUp = priceHistory[priceHistory.length - 1] >= priceHistory[0];
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  grad.addColorStop(0, isUp ? "rgba(0,208,132,0.18)" : "rgba(255,59,92,0.18)");
  grad.addColorStop(1, "rgba(0,0,0,0)");
  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  pts.slice(1).forEach(p => ctx.lineTo(p.x, p.y));
  ctx.lineTo(pts[pts.length-1].x, H);
  ctx.lineTo(pts[0].x, H);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  pts.slice(1).forEach(p => ctx.lineTo(p.x, p.y));
  ctx.strokeStyle = isUp ? "#00d084" : "#ff3b5c";
  ctx.lineWidth = 1.5;
  ctx.stroke();
  const last = pts[pts.length - 1];
  ctx.beginPath();
  ctx.arc(last.x, last.y, 3.5, 0, Math.PI * 2);
  ctx.fillStyle = isUp ? "#00d084" : "#ff3b5c";
  ctx.fill();
}

// ── Liquidity ──
function renderLiquidity(levels, price) {
  if (!levels?.liquidity_zones) return;
  document.getElementById("liq-body").innerHTML = levels.liquidity_zones.map(z => {
    const dp = z.distance_pct, isAbove = dp > 0;
    return `
      <tr class="${z.side === "pivot" ? "pivot-row" : ""}">
        <td class="liq-label">${z.label}</td>
        <td class="liq-price">$${fmt(z.level)}</td>
        <td class="${isAbove ? "liq-dist pos" : "liq-dist neg"}">${(isAbove?"↑ +":"↓ ")+dp.toFixed(2)+"%"}</td>
        <td><span class="strength-pill ${z.strength}">${z.strength}</span></td>
      </tr>`;
  }).join("");
}

// ── Fibonacci ──
function renderFibonacci(levels, price) {
  if (!levels?.fibonacci) return;
  const entries = Object.entries(levels.fibonacci).sort((a,b) => b[1] - a[1]);
  const prices  = entries.map(e => e[1]);
  const mn = Math.min(...prices), mx = Math.max(...prices), rng = mx - mn || 1;
  document.getElementById("fib-list").innerHTML = entries.map(([ratio, p]) => {
    const pct   = ((p - mn) / rng * 100).toFixed(0);
    const isNear = price && Math.abs(p - price) / price < 0.003;
    return `
      <div class="fib-row"${isNear ? ' style="background:rgba(245,158,11,0.06);border-radius:4px;"' : ""}>
        <span class="fib-level">${ratio}</span>
        <div class="fib-bar-track"><div class="fib-bar-pos" style="width:${pct}%"></div></div>
        <span class="fib-price">$${fmt(p)}</span>
      </div>`;
  }).join("");
}

// ── Pivots ──
function renderPivots(levels) {
  if (!levels) return;
  const cells = [
    { key:"R3", val: levels.resistance?.[2], type:"r" },
    { key:"R2", val: levels.resistance?.[1], type:"r" },
    { key:"R1", val: levels.resistance?.[0], type:"r" },
    { key:"PP", val: levels.pivot,           type:"p" },
    { key:"S1", val: levels.support?.[0],    type:"s" },
    { key:"S2", val: levels.support?.[1],    type:"s" },
    { key:"S3", val: levels.support?.[2],    type:"s" },
  ];
  document.getElementById("pivot-grid").innerHTML = cells.map(c => `
    <div class="pv-cell ${c.type}">
      <div class="pv-key">${c.key}</div>
      <div class="pv-val">${c.val ? fmtShort(c.val) : "—"}</div>
    </div>`).join("");
}

// ── Live News Feed (diff-based, animated) ──
const newsState = new Map(); // id -> { el, sentiment }

function newsId(n) {
  // Stable identity across refreshes — prefer link, fall back to title
  return (n.link && n.link.length > 0) ? n.link : ("t:" + (n.title || ""));
}

function newsItemHtml(n) {
  const s        = (n.sentiment  || "neutral").toLowerCase();
  const imp      = (n.impact     || "low").toLowerCase();
  const tier     = (n.source_tier || "unknown").toLowerCase();
  const timeStr  = n.published ? relativeTime(n.published) : "";
  const title    = esc(stripHtml(n.title));
  const summary  = stripHtml(n.summary || "");
  const isNew    = n.is_new === true;
  const conf     = n.confidence || 0;
  const evidence = (n.evidence || []).filter(Boolean);

  const tierBadge = tier !== "unknown"
    ? `<span class="tier-badge ${tier}">${tier === "institutional" ? "INST" : tier === "retail" ? "RETAIL" : "MACRO"}</span>` : "";

  const confBar = conf > 0
    ? `<div class="ni-conf-bar"><div class="ni-conf-fill ${s}" style="width:${Math.round(conf*100)}%"></div></div>` : "";

  const showEvidence = evidence.length > 0 && evidence[0] !== n.title;
  const evidenceHtml = showEvidence
    ? `<div class="ni-evidence">"${esc(evidence[0].slice(0, 200))}"</div>` : "";

  const showSum = summary && summary !== stripHtml(n.title) && summary !== (evidence[0] || "");
  const summaryHtml = showSum ? `<div class="ni-summary">${esc(summary.slice(0, 180))}</div>` : "";

  const signals = n.signals || [];
  const sigBadge = signals.length > 0
    ? `<span class="ni-sig-count">${signals.length} signal${signals.length > 1 ? "s" : ""}</span>` : "";

  const link = n.link ? ` href="${esc(n.link)}" target="_blank" rel="noopener"` : "";
  const linkOpen  = n.link ? `<a class="ni-title-link"${link}>` : "<span>";
  const linkClose = n.link ? `</a>` : "</span>";

  return `
    <div class="news-item ${s} impact-${imp} tier-${tier}${isNew ? " is-new" : ""}" data-sentiment="${s}">
      <div class="ni-heat-bar ${imp}"></div>
      <div class="ni-body">
        <div class="ni-top">
          <div class="ni-title">${isNew ? '<span class="ni-new-badge">NEW</span>' : ""}${tierBadge}${linkOpen}${title}${linkClose}</div>
          <span class="ni-time">${timeStr}</span>
        </div>
        ${evidenceHtml}
        ${summaryHtml}
        ${confBar}
        <div class="ni-bottom">
          <div class="ni-tags">
            <span class="ni-tag ${s}">${s}</span>
            <span class="ni-tag ${imp}">${imp}</span>
            ${sigBadge}
            <span class="ni-source">${esc(n.source || shortSource(n.source_url || ""))}</span>
          </div>
          ${conf > 0 ? `<span class="ni-conf-label">${Math.round(conf*100)}% confidence</span>` : ""}
        </div>
      </div>
    </div>`;
}

function renderNews(news) {
  if (!Array.isArray(news) || news.length === 0) return;

  // Stats header
  const bull   = news.filter(n => n.sentiment === "bullish").length;
  const bear   = news.filter(n => n.sentiment === "bearish").length;
  const neut   = news.length - bull - bear;
  const newCnt = news.filter(n => n.is_new).length;

  document.getElementById("news-badge").textContent = `(${news.length})`;
  document.getElementById("news-stats").innerHTML = `
    <div class="ns-item"><span class="ns-dot b"></span>${bull} Bullish</div>
    <div class="ns-item"><span class="ns-dot s"></span>${bear} Bearish</div>
    <div class="ns-item"><span class="ns-dot n"></span>${neut} Neutral</div>
    ${newCnt > 0 ? `<div class="ns-item ns-new"><span class="ns-dot-new"></span>${newCnt} NEW</div>` : ""}`;

  // Sort newest first (timestamp), NEW boosted, high-impact tiebreak
  const impRank = { high: 3, medium: 2, low: 1 };
  const sorted = [...news]
    .sort((a, b) => {
      if (a.is_new !== b.is_new) return a.is_new ? -1 : 1;
      const ta = a.timestamp || 0;
      const tb = b.timestamp || 0;
      if (tb !== ta) return tb - ta;
      return (impRank[b.impact] || 1) - (impRank[a.impact] || 1);
    })
    .slice(0, MAX_NEWS_ITEMS);

  const feed = document.getElementById("news-feed");
  const incomingIds = new Set(sorted.map(newsId));

  // ── 1. Animate OUT the items that fell off the bottom ──
  for (const [id, entry] of [...newsState.entries()]) {
    if (!incomingIds.has(id)) {
      const el = entry.el;
      el.classList.add("leaving");
      setTimeout(() => { el.remove(); }, 380);
      newsState.delete(id);
    }
  }

  // ── 2. Reconcile order, animate IN new items ──
  let prevSibling = null;
  for (const n of sorted) {
    const id = newsId(n);
    let entry = newsState.get(id);

    if (!entry) {
      // Brand-new item — slide in from the top
      const wrap = document.createElement("div");
      wrap.innerHTML = newsItemHtml(n);
      const node = wrap.firstElementChild;
      node.classList.add("entering");
      newsState.set(id, { el: node, sentiment: n.sentiment });

      if (prevSibling) {
        prevSibling.insertAdjacentElement("afterend", node);
      } else {
        feed.insertBefore(node, feed.firstChild);
      }
      requestAnimationFrame(() => {
        requestAnimationFrame(() => node.classList.remove("entering"));
      });
    } else {
      // Existing — verify it's in the right slot
      const expectedPrev = prevSibling;
      if (entry.el.previousElementSibling !== expectedPrev) {
        if (expectedPrev) {
          expectedPrev.insertAdjacentElement("afterend", entry.el);
        } else {
          feed.insertBefore(entry.el, feed.firstChild);
        }
      }
      // Update transient bits — NEW badge fades after the article is no longer new
      const wasNew = entry.el.classList.contains("is-new");
      const isNew  = n.is_new === true;
      if (wasNew && !isNew) entry.el.classList.remove("is-new");
      if (!wasNew && isNew) entry.el.classList.add("is-new");
    }

    prevSibling = newsState.get(id).el;
  }

  applyFilter(activeFilter);
}

document.querySelectorAll(".nf-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nf-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilter = btn.dataset.filter;
    applyFilter(activeFilter);
  });
});

function applyFilter(f) {
  document.querySelectorAll(".news-item").forEach(el => {
    el.style.display = (f === "all" || el.dataset.sentiment === f) ? "" : "none";
  });
}

// ── Divergence Alert (Institutional vs Retail) ──
function renderDivergence(div) {
  let el = document.getElementById("divergence-alert");
  if (!el) return;

  if (!div || !div.divergence) {
    el.style.display = "none";
    return;
  }

  const type  = div.divergence_type || "";
  const score = Math.round((div.divergence_score || 0) * 100);
  const inst  = div.institutional || {};
  const ret   = div.retail || {};

  const isBull = type === "SMART_MONEY_LONG";
  const arrow  = isBull ? "▲" : "▼";
  const cls    = isBull ? "div-bull" : "div-bear";
  const label  = isBull
    ? "SMART MONEY LONG — Institutions accumulating while retail sells"
    : "SMART MONEY SHORT — Institutions distributing while retail buys";

  el.style.display = "";
  el.className = `divergence-card ${cls}`;
  el.innerHTML = `
    <div class="div-icon">⚡</div>
    <div class="div-content">
      <div class="div-label">[SMART_MONEY_DIVERGENCE]</div>
      <div class="div-desc">${arrow} ${label}</div>
      <div class="div-stats">
        <span class="div-stat inst">INST ${inst.bullish||0}↑ ${inst.bearish||0}↓ / ${inst.total||0}</span>
        <span class="div-sep">vs</span>
        <span class="div-stat retail">RETAIL ${ret.bullish||0}↑ ${ret.bearish||0}↓ / ${ret.total||0}</span>
        <span class="div-score">Divergence: ${score}%</span>
      </div>
    </div>`;
}

// ── Status Bar Intelligence Update ──
function updateStatusBar(news, data) {
  const el = document.getElementById("status-msg");
  if (!el || !news) return;
  const total  = news.length;
  const inst   = news.filter(n => n.source_tier === "institutional").length;
  const withEv = news.filter(n => (n.evidence||[]).length > 0).length;
  const high   = news.filter(n => n.impact === "high").length;
  const src    = data?.market?.source || "—";
  el.textContent =
    `${total} articles · ${inst} institutional · ${withEv} with evidence · ${high} high-impact · ${src}`;
}

// ── Helpers ──
function fmt(n) {
  if (n == null || isNaN(n)) return "—";
  return Number(n).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
}
function fmtShort(n) { return n == null ? "—" : Number(n).toFixed(0); }
function setEl(id, val) { const el = document.getElementById(id); if (el) el.textContent = val; }
function esc(s) { return String(s||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
function stripHtml(s) {
  return String(s||"").replace(/<[^>]*>/g,"")
    .replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">")
    .replace(/&nbsp;/g," ").trim();
}
function dirColor(d) {
  return d==="BUY"?"#00d084":d==="SELL"?"#ff3b5c":"#f59e0b";
}
function setLive(on) {
  document.getElementById("live-dot").className = "live-dot"+(on?" on":"");
}
function shortSource(url) {
  try { return new URL(url).hostname.replace("www.","").replace("feeds.",""); }
  catch { return url?.slice(0,20)||""; }
}
function relativeTime(str) {
  try {
    const diff = Math.floor((Date.now() - new Date(str)) / 60000);
    if (diff < 1) return "just now";
    if (diff < 60) return diff + "m ago";
    if (diff < 1440) return Math.floor(diff/60) + "h ago";
    return Math.floor(diff/1440) + "d ago";
  } catch { return ""; }
}

// ── Start ──
connectWS();

// ═══ MODE SELECTOR + BACKTEST (v3.4) ═══
let _activeMode = "DAILY";

async function loadActiveMode() {
  try {
    const res = await fetch("/mode");
    if (!res.ok) return;
    const d = await res.json();
    const activeName = d?.active?.name || d?.active;
    if (activeName && typeof activeName === "string") {
      _activeMode = activeName;
      const sel = document.getElementById("mode-select");
      if (sel) sel.value = activeName;
    }
  } catch (e) { /* silent */ }
}

async function setMode(newMode) {
  const sel  = document.getElementById("mode-select");
  const auto = document.getElementById("mode-auto-btn");
  const prev = _activeMode;
  if (sel)  sel.disabled  = true;
  if (auto) auto.disabled = true;
  try {
    const res = await fetch("/mode?mode=" + encodeURIComponent(newMode), { method: "POST" });
    if (!res.ok) {
      if (res.status === 401 || res.status === 403) {
        document.getElementById("status-msg").textContent =
          "Mode change requires admin token";
      }
      if (sel) sel.value = prev;
      return false;
    }
    _activeMode = newMode;
    document.getElementById("status-msg").textContent =
      "Mode → " + newMode + " · recalculating entry/SL/TP…";
    // ★ Re-fetch decision with new mode to update trade levels + smart money + consensus
    setTimeout(() => fetchDecision(), 200);
    return true;
  } catch (e) {
    if (sel) sel.value = prev;
    return false;
  } finally {
    if (sel)  sel.disabled  = false;
    if (auto) auto.disabled = false;
  }
}

async function autoSuggestMode() {
  const auto = document.getElementById("mode-auto-btn");
  if (auto) { auto.disabled = true; auto.textContent = "…"; }
  try {
    const res = await fetch("/mode/auto");
    if (!res.ok) return;
    const d = await res.json();
    const suggested = d?.suggested;
    if (!suggested) return;
    const reason = Array.isArray(d.reasoning) ? d.reasoning[0] : (d.reason || "");
    document.getElementById("status-msg").textContent =
      "Suggested: " + suggested + (reason ? " — " + reason : "");
    const sel = document.getElementById("mode-select");
    if (sel) sel.value = suggested;
    await setMode(suggested);
  } catch (e) { /* silent */ }
  finally {
    if (auto) { auto.disabled = false; auto.textContent = "AUTO"; }
  }
}

async function runBacktest() {
  const btn    = document.getElementById("bt-run-btn");
  const status = document.getElementById("bt-status");
  const grid   = document.getElementById("bt-grid");
  if (btn)    { btn.disabled = true; btn.textContent = "…"; }
  if (status) { status.textContent = "Running 2-year backtest for " + _activeMode + "…"; }
  try {
    const res = await fetch("/backtest?mode=" + encodeURIComponent(_activeMode));
    if (!res.ok) {
      if (status) status.textContent = "Backtest failed (HTTP " + res.status + ")";
      return;
    }
    const d = await res.json();
    const r = d?.results || d;
    const set = (id, v, cls) => {
      const el = document.getElementById(id); if (!el) return;
      el.textContent = v;
      el.classList.remove("pos","neg");
      if (cls) el.classList.add(cls);
    };
    const trades = r.trades ?? r.total_trades ?? 0;
    const wr     = r.win_rate ?? r.winrate ?? 0;
    const totalR = r.total_r ?? r.totalR ?? r.r_total ?? 0;
    const pf     = r.profit_factor ?? r.pf ?? 0;
    const dd     = r.max_drawdown ?? r.max_dd ?? r.maxDrawdown ?? 0;
    const exp    = r.expectancy ?? r.expectancy_r ?? (trades ? totalR / trades : 0);
    set("bt-trades", trades);
    set("bt-wr",     (wr * 100).toFixed(1) + "%", wr >= 0.5 ? "pos" : (wr >= 0.45 ? "" : "neg"));
    set("bt-totalr", (totalR >= 0 ? "+" : "") + Number(totalR).toFixed(1) + "R",
                     totalR >= 0 ? "pos" : "neg");
    set("bt-pf",     Number(pf).toFixed(2), pf >= 1.5 ? "pos" : (pf >= 1 ? "" : "neg"));
    set("bt-dd",     Number(dd).toFixed(1) + "R", dd >= 0 ? "neg" : "neg");
    set("bt-exp",    (exp >= 0 ? "+" : "") + Number(exp).toFixed(2) + "R",
                     exp >= 0 ? "pos" : "neg");
    if (grid)   grid.style.display = "grid";
    if (status) status.textContent = "Mode " + _activeMode + " · " +
      (r.horizon ? r.horizon + "-day exit" : "default exit") + " · last run " +
      new Date().toLocaleTimeString();
  } catch (e) {
    if (status) status.textContent = "Backtest error: " + e.message;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "RUN"; }
  }
}

// Wire up controls once DOM is ready
(function wireModeAndBacktest() {
  const init = () => {
    const sel  = document.getElementById("mode-select");
    const auto = document.getElementById("mode-auto-btn");
    const btn  = document.getElementById("bt-run-btn");
    if (sel)  sel.addEventListener("change", e => setMode(e.target.value));
    if (auto) auto.addEventListener("click", autoSuggestMode);
    if (btn)  btn.addEventListener("click", runBacktest);
    loadActiveMode();
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

// ═══ NEURAL NETWORK — AGENT CONSENSUS (v3.5) ═══
let _decisionCache = null;
let _decisionTimer = null;

async function fetchDecision() {
  try {
    const res = await fetch("/decision");
    if (!res.ok) return;
    _decisionCache = await res.json();
    renderConsensus(_decisionCache);
    renderSmartMoney(_decisionCache.smart_money);
    // Update trade levels with mode-aware execution
    renderTradeLevels(lastData?.signal || {});
    // Sync header signal badge + confidence from decision fusion
    _syncSignalFromDecision(_decisionCache);
  } catch (_) {}
}

function _syncSignalFromDecision(d) {
  if (!d) return;
  const final   = d.final || {};
  const action  = final.action;
  const conf    = final.confidence;
  const exec    = d.execution || {};
  const mode    = d.active_mode || _activeMode;

  // Update header badge action if we have a clear decision
  if (action && action !== "WAIT" && conf > 0.65) {
    const badge = document.getElementById("h-signal-badge");
    if (badge) { badge.className = "signal-badge " + action; }
    const hDir  = document.getElementById("h-dir");
    if (hDir)   hDir.textContent = action;
  }

  // Update confidence bar from fused confidence (more accurate than base signal)
  if (conf != null) {
    const bar = document.getElementById("conf-bar");
    if (bar) {
      bar.style.width      = Math.round(conf * 100) + "%";
      bar.style.background = dirColor(action || "WAIT");
    }
    const val = document.getElementById("conf-val");
    if (val) val.textContent = Math.round(conf * 100) + "%";
  }

  // Show active mode timeframe in status
  const sm = d.status_msg;
  if (!sm) {
    const modesMap = { W1: "LONG", D1: "DAILY", H4: "MID", H4_intensive: "SCALP" };
    const modeName = modesMap[mode] || mode;
    const tier     = d.fusion?.confidence_tier || "";
    const execStat = exec.status === "EXECUTED" ? `Entry $${fmt(exec.entry)}` : "WAIT";
    const el = document.getElementById("status-msg");
    if (el && !wsConnected) {
      el.textContent = `${modeName} mode · ${tier} confidence · ${execStat}`;
    }
  }
}

function renderConsensus(d) {
  if (!d) return;
  const auto    = d.auto     || {};
  const fusion  = d.fusion   || {};
  const modes   = d.mode_brains || [];
  const risk    = d.risk     || {};
  const final_  = d.final    || {};

  // ── Final badge ───────────────────────────────────────────────
  const badge = document.getElementById("cnx-final-badge");
  if (badge) {
    const act = final_.action || "WAIT";
    badge.textContent = act;
    badge.className   = "cnx-final-badge " + act;
  }

  // ── AUTO row ──────────────────────────────────────────────────
  const modeEl  = document.getElementById("cnx-auto-mode");
  const scoreEl = document.getElementById("cnx-auto-score");
  const reaEl   = document.getElementById("cnx-auto-reason");
  if (modeEl)  modeEl.textContent  = auto.winner   || "—";
  if (scoreEl) scoreEl.textContent = auto.score != null ? (auto.score * 100).toFixed(0) + "%" : "—";
  if (reaEl)   reaEl.textContent   = (auto.reason || "").replace(/Best brain:.*?·\s*/, "");

  // ── Vote counters ─────────────────────────────────────────────
  const votes = auto.votes || {};
  const waitN = 4 - (votes.BUY || 0) - (votes.SELL || 0);
  const setN  = (id, n) => { const el = document.getElementById(id); if (el) el.textContent = n; };
  setN("cnx-vote-buy-n",  votes.BUY  || 0);
  setN("cnx-vote-sell-n", votes.SELL || 0);
  setN("cnx-vote-wait-n", Math.max(0, waitN));

  // ── Mode rows ─────────────────────────────────────────────────
  const modesEl = document.getElementById("cnx-modes");
  if (modesEl && modes.length) {
    const winner = auto.winner;
    modesEl.innerHTML = modes.map(m => {
      const isW  = m.mode === winner;
      const dec  = m.decision || "WAIT";
      const pct  = Math.round((m.score || 0) * 100);
      return `
        <div class="cnx-mode-row ${dec}${isW ? " winner" : ""}">
          <span class="cnx-mode-name">${m.mode}</span>
          <span class="cnx-mode-decision ${dec}">${dec}</span>
          <div class="cnx-mode-bar-track">
            <div class="cnx-mode-bar-fill ${dec}" style="width:${pct}%"></div>
          </div>
          <span class="cnx-mode-score">${pct}%</span>
          ${isW ? '<span class="cnx-mode-winner-star">★</span>' : '<span style="width:12px"></span>'}
        </div>`;
    }).join("");
  }

  // ── Fusion row ────────────────────────────────────────────────
  const fusionRow = document.getElementById("cnx-fusion-row");
  if (fusionRow) {
    fusionRow.style.display = "";
    const confEl = document.getElementById("cnx-fused-conf");
    const tierEl = document.getElementById("cnx-fused-tier");
    const riskEl = document.getElementById("cnx-risk-mini");
    if (confEl) confEl.textContent = fusion.fused_conf != null
      ? (fusion.fused_conf * 100).toFixed(1) + "%" : "—";
    if (tierEl) {
      const tier = fusion.confidence_tier || "—";
      tierEl.textContent = tier;
      tierEl.className   = "cnx-f-tier " + tier;
    }
    if (riskEl) {
      const allow = risk.allow;
      const size  = risk.position_size;
      riskEl.innerHTML = allow == null ? "" :
        `<span style="color:${allow ? "#00d084" : "#ff3b5c"}">` +
        (allow ? `✓ ${(size * 100).toFixed(2)}% size` : "✗ BLOCKED") +
        `</span><br><span style="opacity:.5;font-size:9px">DD ${(risk.drawdown_today*100).toFixed(2)}%</span>`;
    }
  }
}

// Poll /decision every 10s — drives Smart Money Radar + Trade Levels + Consensus
(function startConsensusPolling() {
  const init = () => {
    fetchDecision();
    _decisionTimer = setInterval(fetchDecision, 10000);
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
