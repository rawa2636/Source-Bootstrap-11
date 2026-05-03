/* ═══════════════════════════════════════════════════════════
   XAUUSD Unified Intelligence Terminal — 2026
   Unified Brain: OrderFlow + Trap Engine + Macro + Fusion + Risk
═══════════════════════════════════════════════════════════ */

const REFRESH_MS = 7000;

const priceHistory = [];
const MAX_HIST = 60;
let prevPrice = null;
let activeFilter = "all";
let lastData = null;

// ── Clock ──────────────────────────────────────────────────
function updateClock() {
  document.getElementById("clock").textContent =
    new Date().toUTCString().slice(17, 25) + " UTC";
}
setInterval(updateClock, 1000);
updateClock();

// ── Main fetch loop ────────────────────────────────────────
async function load() {
  try {
    const res = await fetch("/intelligence");
    if (!res.ok) throw new Error(res.status);
    lastData = await res.json();
    render(lastData);
    setLive(true);
    document.getElementById("last-update").textContent =
      "Last update: " + new Date().toLocaleTimeString();
    document.getElementById("status-msg").textContent =
      `${lastData.news_count} articles · ${lastData.market?.source || "—"} · Brain: ${lastData.signal?.direction || "—"}`;
  } catch (e) {
    setLive(false);
    document.getElementById("status-msg").textContent = "Reconnecting to intelligence streams…";
  }
}

// ── Master render ──────────────────────────────────────────
function render(data) {
  const { signal, market, levels, news, sentiment, correlation, agents, risk, execution } = data;

  renderHeader(signal, market, agents?.trap);
  renderSignalCard(signal);
  renderAgents(agents, signal);
  renderTrapAlert(agents?.trap);
  renderTradeLevels(execution || signal);
  renderRisk(risk);
  renderWeights(signal);
  renderMarketStats(market, sentiment, correlation);
  renderPrice(market, levels);
  renderLiquidity(levels, market.xauusd);
  renderFibonacci(levels, market.xauusd);
  renderPivots(levels);
  renderReasons(signal?.reasons || []);
  renderNews(news);
}

// ── Header ────────────────────────────────────────────────
function renderHeader(signal, market, trap) {
  const price = market?.xauusd || 0;
  const dir   = signal?.direction || "WAIT";

  document.getElementById("h-price").textContent =
    price ? "$" + fmt(price) : "—";

  const change = prevPrice && price
    ? ((price - prevPrice) / prevPrice * 100).toFixed(3) : null;
  const chEl = document.getElementById("h-change");
  if (change !== null) {
    const up = parseFloat(change) >= 0;
    chEl.textContent = (up ? "▲" : "▼") + " " + Math.abs(change) + "%";
    chEl.className = "ticker-change " + (up ? "up" : "down");
  }

  const badge = document.getElementById("h-signal-badge");
  badge.className = "signal-badge " + dir;
  document.getElementById("h-dir").textContent = dir;

  // Trap alert in header
  const trapEl = document.getElementById("trap-header");
  if (trap?.alert) {
    trapEl.style.display = "flex";
    trapEl.textContent = "⚠ " + (trap.trap_type?.replace("_", " ").toUpperCase() || "TRAP ALERT");
  } else {
    trapEl.style.display = "none";
  }
}

// ── Signal Card ───────────────────────────────────────────
function renderSignalCard(signal) {
  const dir   = signal?.direction || "WAIT";
  const conf  = signal?.confidence || 0;
  const score = signal?.score || 0;

  const dirEl = document.getElementById("direction");
  dirEl.textContent = dir;
  dirEl.className = "direction-display " + dir;

  document.getElementById("conf-bar").style.width    = (conf * 100) + "%";
  document.getElementById("conf-bar").style.background = dirColor(dir);
  document.getElementById("conf-val").textContent = (conf * 100).toFixed(0) + "%";

  const absScore = Math.abs(score);
  const circ = 201.1;
  const offset = circ - (absScore * circ);
  const ring = document.getElementById("ring-fill");
  ring.style.strokeDashoffset = offset;
  ring.style.stroke = dirColor(dir);
  document.getElementById("ring-val").textContent = conf.toFixed(2);
}

// ── Brain Agents ──────────────────────────────────────────
function renderAgents(agents, signal) {
  if (!agents) return;

  const { orderflow, trap, macro } = agents;

  // OrderFlow
  const ofScore = orderflow?.score ?? 0.5;
  setEl("ag-of-label", orderflow?.label || "—");
  setEl("ag-of-score", pct(ofScore));
  styleBar("ag-of-bar", ofScore, dirColor(orderflow?.delta === 1 ? "BUY" : orderflow?.delta === -1 ? "SELL" : "WAIT"));

  // Trap Engine (inverted: higher trap = more red)
  const trScore = trap?.trap_score ?? 0;
  setEl("ag-tr-label", trap?.label || "Clear");
  setEl("ag-tr-score", pct(trScore));
  styleBar("ag-tr-bar", trScore, trScore > 0.3 ? "#ff3b5c" : "#4a6a88");

  // Macro
  const maScore = macro?.macro_score ?? 0.5;
  setEl("ag-ma-label", macro?.label || "—");
  setEl("ag-ma-score", pct(maScore));
  styleBar("ag-ma-bar", maScore, dirColor(macro?.bias === "bullish" ? "BUY" : macro?.bias === "bearish" ? "SELL" : "WAIT"));

  // Component scores breakdown
  const cs = signal?.component_scores || {};
  const compEl = document.getElementById("comp-scores");
  if (Object.keys(cs).length) {
    compEl.innerHTML = Object.entries(cs).map(([k, v]) => `
      <div class="cb-item">
        <span class="cb-key">${k}</span>
        <span class="cb-val">${typeof v === "number" ? v.toFixed(3) : v}</span>
      </div>`).join("");
  }
}

function styleBar(id, val, color) {
  const el = document.getElementById(id);
  if (!el) return;
  el.style.width = (val * 100) + "%";
  el.style.background = color;
  el.style.transition = "width 0.8s ease, background 0.4s";
}

// ── Trap Alert ────────────────────────────────────────────
function renderTrapAlert(trap) {
  const card = document.getElementById("trap-card");
  if (!trap?.alert) { card.style.display = "none"; return; }

  card.style.display = "block";
  document.getElementById("trap-type").textContent =
    (trap.trap_type || "Trap").replace("_", " ").toUpperCase();

  document.getElementById("trap-reasons").innerHTML =
    (trap.reasons || []).map(r =>
      `<span class="trap-reason-tag">${r}</span>`
    ).join("");
}

// ── Trade / Execution Levels ──────────────────────────────
function renderTradeLevels(exec) {
  const tps = exec?.take_profit || [];
  setEl("tl-entry", exec?.entry    ? "$" + fmt(exec.entry)    : "—");
  setEl("tl-sl",    exec?.stop_loss ? "$" + fmt(exec.stop_loss) : "—");
  setEl("tl-tp1",   tps[0] ? "$" + fmt(tps[0]) : "—");
  setEl("tl-tp2",   tps[1] ? "$" + fmt(tps[1]) : "—");
  setEl("tl-tp3",   tps[2] ? "$" + fmt(tps[2]) : "—");
  setEl("rr-val",   exec?.risk_reward ? exec.risk_reward + " : 1" : "— : 1");
}

// ── Risk Management ───────────────────────────────────────
function renderRisk(risk) {
  if (!risk) return;
  setEl("risk-size",   risk.position_size != null ? risk.position_size.toFixed(5) + " lot" : "—");
  setEl("risk-pct",    risk.risk_pct != null ? risk.risk_pct + "%" : "—");
  setEl("risk-dd",     risk.drawdown_today != null ? risk.drawdown_today + "%" : "—");
  setEl("risk-trades", risk.trades_today != null ? risk.trades_today + " / 8" : "—");

  const statusEl = document.getElementById("risk-status");
  if (risk.allow) {
    statusEl.textContent  = "✓ RISK APPROVED";
    statusEl.className    = "risk-status ok";
  } else {
    statusEl.textContent  = "✗ " + (risk.reason || "BLOCKED").replace(/_/g, " ").toUpperCase();
    statusEl.className    = "risk-status blocked";
  }
}

// ── Adaptive Weights ──────────────────────────────────────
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

// ── Market Stats ──────────────────────────────────────────
function renderMarketStats(market, sentiment, correlation) {
  const vol = market?.volatility;
  setEl("sc-vol", vol != null ? (vol * 100).toFixed(1) + "%" : "—");

  const usdWeak = correlation?.usd_weakness === 1;
  const usdEl = document.getElementById("sc-usd");
  usdEl.textContent = usdWeak ? "YES" : "NO";
  usdEl.className = "sc-val " + (usdWeak ? "yes" : "no");

  const label = sentiment?.label || "neutral";
  const sentEl = document.getElementById("sc-sent");
  sentEl.textContent = label.charAt(0).toUpperCase() + label.slice(1);
  sentEl.className = "sc-val " + label;

  setEl("sc-src", market?.source || "—");
}

// ── Price + Sparkline ─────────────────────────────────────
function renderPrice(market, levels) {
  const price = market?.xauusd || 0;
  if (price > 0) { priceHistory.push(price); if (priceHistory.length > MAX_HIST) priceHistory.shift(); }
  document.getElementById("price-main").textContent = price ? "$" + fmt(price) : "—";
  document.getElementById("price-source").textContent = market?.source || "—";
  document.getElementById("daily-range").textContent = levels?.daily_range_est ? "±$" + fmt(levels.daily_range_est) : "—";
  drawSparkline(price);
  prevPrice = price || prevPrice;
}

function drawSparkline(currentPrice) {
  const canvas = document.getElementById("sparkline");
  const ctx = canvas.getContext("2d");
  canvas.width  = canvas.offsetWidth * window.devicePixelRatio;
  canvas.height = 60 * window.devicePixelRatio;
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
  const W = canvas.offsetWidth, H = 60;
  ctx.clearRect(0, 0, W, H);
  if (priceHistory.length < 2) return;

  const min = Math.min(...priceHistory), max = Math.max(...priceHistory);
  const range = max - min || 1;
  const pad = 6;
  const pts = priceHistory.map((p, i) => ({
    x: (i / (priceHistory.length - 1)) * (W - pad * 2) + pad,
    y: H - pad - ((p - min) / range) * (H - pad * 2),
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

// ── Liquidity Zones ───────────────────────────────────────
function renderLiquidity(levels, price) {
  if (!levels?.liquidity_zones) return;
  document.getElementById("liq-body").innerHTML = levels.liquidity_zones.map(z => {
    const distPct   = z.distance_pct;
    const isAbove   = distPct > 0;
    const distClass = isAbove ? "liq-dist pos" : "liq-dist neg";
    const distLabel = (isAbove ? "↑ +" : "↓ ") + Math.abs(distPct).toFixed(2) + "%";
    const isPivot   = z.side === "pivot";
    return `
      <tr class="${isPivot ? "pivot-row" : ""}">
        <td class="liq-label">${z.label}</td>
        <td class="liq-price">$${fmt(z.level)}</td>
        <td class="${distClass}">${distLabel}</td>
        <td><span class="strength-pill ${z.strength}">${z.strength}</span></td>
      </tr>`;
  }).join("");
}

// ── Fibonacci ─────────────────────────────────────────────
function renderFibonacci(levels, price) {
  if (!levels?.fibonacci) return;
  const entries = Object.entries(levels.fibonacci).sort((a, b) => b[1] - a[1]);
  const prices  = entries.map(e => e[1]);
  const mn = Math.min(...prices), mx = Math.max(...prices), range = mx - mn || 1;

  document.getElementById("fib-list").innerHTML = entries.map(([ratio, p]) => {
    const pct   = ((p - mn) / range * 100).toFixed(0);
    const isNear = price && Math.abs(p - price) / price < 0.003;
    return `
      <div class="fib-row" ${isNear ? 'style="background:rgba(245,158,11,0.06);border-radius:4px;"' : ""}>
        <span class="fib-level">${ratio}</span>
        <div class="fib-bar-track"><div class="fib-bar-pos" style="width:${pct}%"></div></div>
        <span class="fib-price">$${fmt(p)}</span>
      </div>`;
  }).join("");
}

// ── Pivot Points ──────────────────────────────────────────
function renderPivots(levels) {
  if (!levels) return;
  const cells = [
    { key: "R3", val: levels.resistance?.[2], type: "r" },
    { key: "R2", val: levels.resistance?.[1], type: "r" },
    { key: "R1", val: levels.resistance?.[0], type: "r" },
    { key: "PP", val: levels.pivot,            type: "p" },
    { key: "S1", val: levels.support?.[0],    type: "s" },
    { key: "S2", val: levels.support?.[1],    type: "s" },
    { key: "S3", val: levels.support?.[2],    type: "s" },
  ];
  document.getElementById("pivot-grid").innerHTML = cells.map(c => `
    <div class="pv-cell ${c.type}">
      <div class="pv-key">${c.key}</div>
      <div class="pv-val">${c.val ? fmtShort(c.val) : "—"}</div>
    </div>`).join("");
}

// ── Brain Decision Chain ──────────────────────────────────
function renderReasons(reasons) {
  document.getElementById("reasons-list").innerHTML = reasons.map(r => {
    const isTrap = r.includes("trap") || r.includes("⚠");
    const isBuy  = r.includes("BUY");
    const isSell = r.includes("SELL");
    const cls = isTrap ? "warn" : isBuy ? "buy" : isSell ? "sell" : "";
    return `<div class="reason-item ${cls}">${esc(r)}</div>`;
  }).join("");
}

// ── News Feed ─────────────────────────────────────────────
function renderNews(news) {
  if (!Array.isArray(news) || !news.length) return;

  const bull = news.filter(n => n.sentiment === "bullish").length;
  const bear = news.filter(n => n.sentiment === "bearish").length;
  const neut = news.length - bull - bear;

  document.getElementById("news-badge").textContent = `(${news.length})`;
  document.getElementById("news-stats").innerHTML = `
    <div class="ns-item"><span class="ns-dot b"></span>${bull} Bullish</div>
    <div class="ns-item"><span class="ns-dot s"></span>${bear} Bearish</div>
    <div class="ns-item"><span class="ns-dot n"></span>${neut} Neutral</div>`;

  document.getElementById("news-feed").innerHTML = news.map(n => {
    const s = (n.sentiment || "neutral").toLowerCase();
    const imp = (n.impact || "low").toLowerCase();
    const time = n.published ? relativeTime(n.published) : "";
    const title = esc(stripHtml(n.title));
    const summary = stripHtml(n.summary || "");
    const showSum = summary && !summary.startsWith(stripHtml(n.title).slice(0, 55));
    return `
      <div class="news-item ${s}" data-sentiment="${s}">
        <div class="ni-top">
          <div class="ni-title">${title}</div>
          <span class="ni-time">${time}</span>
        </div>
        ${showSum ? `<div class="ni-summary">${esc(summary.slice(0, 175))}</div>` : ""}
        <div class="ni-tags">
          <span class="ni-tag ${s}">${s}</span>
          <span class="ni-tag ${imp}">${imp}</span>
          <span class="ni-source">${shortSource(n.source)}</span>
        </div>
      </div>`;
  }).join("");

  applyFilter(activeFilter);
}

// ── News Filter ───────────────────────────────────────────
document.querySelectorAll(".nf-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nf-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilter = btn.dataset.filter;
    applyFilter(activeFilter);
  });
});

function applyFilter(filter) {
  document.querySelectorAll(".news-item").forEach(el => {
    el.style.display = (filter === "all" || el.dataset.sentiment === filter) ? "" : "none";
  });
}

// ── Utilities ─────────────────────────────────────────────
function fmt(n) {
  if (n == null || isNaN(n)) return "—";
  return Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtShort(n) { return n != null ? Number(n).toFixed(0) : "—"; }
function pct(v)       { return v != null ? (v * 100).toFixed(0) + "%" : "—"; }
function setEl(id, val) { const el = document.getElementById(id); if (el) el.textContent = val; }
function esc(str) {
  return String(str || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}
function stripHtml(str) {
  return String(str || "").replace(/<[^>]*>/g, "")
    .replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&nbsp;/g," ").trim();
}
function dirColor(dir) {
  return dir === "BUY" ? "#00d084" : dir === "SELL" ? "#ff3b5c" : "#f59e0b";
}
function setLive(on) {
  document.getElementById("live-dot").className = "live-dot" + (on ? " on" : "");
}
function shortSource(url) {
  try { return new URL(url).hostname.replace("www.", "").replace("feeds.", ""); }
  catch { return String(url || "").slice(0, 22); }
}
function relativeTime(str) {
  try {
    const diff = Math.floor((Date.now() - new Date(str)) / 60000);
    if (diff < 1) return "just now";
    if (diff < 60) return diff + "m ago";
    if (diff < 1440) return Math.floor(diff / 60) + "h ago";
    return Math.floor(diff / 1440) + "d ago";
  } catch { return ""; }
}

// ── Boot ──────────────────────────────────────────────────
load();
setInterval(load, REFRESH_MS);
