/* ═══ XAU/USD Intelligence Terminal — 2026 ═══ */

const REFRESH_MS = 7000;

// Price history for sparkline
const priceHistory = [];
const MAX_HIST = 60;
let prevPrice = null;
let activeFilter = "all";
let lastData = null;

// ── Clock ──
function updateClock() {
  const now = new Date();
  document.getElementById("clock").textContent =
    now.toUTCString().slice(17, 25) + " UTC";
}
setInterval(updateClock, 1000);
updateClock();

// ── Main fetch loop ──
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
      `${lastData.news_count} articles processed · ${lastData.market?.source || "—"}`;
  } catch (e) {
    setLive(false);
    document.getElementById("status-msg").textContent = "Reconnecting…";
  }
}

function render(data) {
  const { signal, market, levels, news, sentiment, correlation } = data;
  renderHeader(signal, market);
  renderSignalCard(signal);
  renderTradeLevels(signal);
  renderWeights(signal);
  renderMarketStats(market, sentiment, correlation);
  renderPrice(market, levels);
  renderLiquidity(levels, market.xauusd);
  renderFibonacci(levels, market.xauusd);
  renderPivots(levels);
  renderNews(news);
}

// ── Header ──
function renderHeader(signal, market) {
  const price = market?.xauusd || 0;
  const dir = signal?.direction || "WAIT";

  document.getElementById("h-price").textContent =
    price ? "$" + fmt(price) : "—";

  const change = prevPrice && price
    ? ((price - prevPrice) / prevPrice * 100).toFixed(3)
    : null;

  const chEl = document.getElementById("h-change");
  if (change !== null) {
    const up = parseFloat(change) >= 0;
    chEl.textContent = (up ? "▲" : "▼") + " " + Math.abs(change) + "%";
    chEl.className = "ticker-change " + (up ? "up" : "down");
  }

  const badge = document.getElementById("h-signal-badge");
  badge.className = "signal-badge " + dir;
  document.getElementById("h-dir").textContent = dir;
}

// ── Signal Card ──
function renderSignalCard(signal) {
  const dir  = signal?.direction || "WAIT";
  const conf = signal?.confidence || 0;
  const score = signal?.score || 0;
  const absScore = Math.abs(score);

  const dirEl = document.getElementById("direction");
  dirEl.textContent = dir;
  dirEl.className = "direction-display " + dir;

  // Confidence bar
  document.getElementById("conf-bar").style.width = (conf * 100) + "%";
  document.getElementById("conf-bar").style.background = dirColor(dir);
  document.getElementById("conf-val").textContent = (conf * 100).toFixed(0) + "%";

  // Ring
  const circ = 201.1;
  const offset = circ - (absScore * circ);
  const ring = document.getElementById("ring-fill");
  ring.style.strokeDashoffset = offset;
  ring.style.stroke = dirColor(dir);
  document.getElementById("ring-val").textContent = score.toFixed(2);
}

// ── Trade Levels ──
function renderTradeLevels(signal) {
  const dir = signal?.direction || "WAIT";
  const tps = signal?.take_profit || [];

  setEl("tl-entry", signal?.entry ? "$" + fmt(signal.entry) : "—");
  setEl("tl-sl",    signal?.stop_loss ? "$" + fmt(signal.stop_loss) : "—");
  setEl("tl-tp1",   tps[0] ? "$" + fmt(tps[0]) : "—");
  setEl("tl-tp2",   tps[1] ? "$" + fmt(tps[1]) : "—");
  setEl("tl-tp3",   tps[2] ? "$" + fmt(tps[2]) : "—");
  setEl("rr-val",   signal?.risk_reward ? signal.risk_reward + " : 1" : "— : 1");
}

// ── Weights ──
function renderWeights(signal) {
  const w = signal?.weights_used || {};
  const el = document.getElementById("weights-list");
  el.innerHTML = Object.entries(w).map(([k, v]) => `
    <div class="w-row">
      <span class="w-key">${k}</span>
      <div class="w-track"><div class="w-fill" style="width:${(v*100).toFixed(1)}%"></div></div>
      <span class="w-pct">${(v*100).toFixed(1)}%</span>
    </div>`).join("");

  // Accuracy badge
  fetch("/memory").then(r => r.json()).then(m => {
    const acc = m.accuracy ? (m.accuracy * 100).toFixed(0) + "% acc" : "";
    document.getElementById("acc-badge").textContent = acc;
  }).catch(() => {});
}

// ── Market Stats ──
function renderMarketStats(market, sentiment, correlation) {
  const vol = market?.volatility;
  setEl("sc-vol",  vol != null ? (vol * 100).toFixed(1) + "%" : "—");

  const usdWeak = correlation?.usd_weakness === 1;
  const usdEl = document.getElementById("sc-usd");
  usdEl.textContent = usdWeak ? "YES" : "NO";
  usdEl.className = "sc-val " + (usdWeak ? "yes" : "no");

  const label = sentiment?.label || "neutral";
  const sentEl = document.getElementById("sc-sent");
  sentEl.textContent = label.charAt(0).toUpperCase() + label.slice(1);
  sentEl.className = "sc-val " + label;

  const srcEl = document.getElementById("sc-src");
  srcEl.textContent = market?.source || "—";
  srcEl.className = "sc-val small";
}

// ── Price + Sparkline ──
function renderPrice(market, levels) {
  const price = market?.xauusd || 0;

  if (price > 0) {
    priceHistory.push(price);
    if (priceHistory.length > MAX_HIST) priceHistory.shift();
  }

  document.getElementById("price-main").textContent =
    price ? "$" + fmt(price) : "—";
  document.getElementById("price-source").textContent =
    market?.source || "—";
  document.getElementById("daily-range").textContent =
    levels?.daily_range_est ? "±$" + fmt(levels.daily_range_est) : "—";

  drawSparkline(price);
  prevPrice = price || prevPrice;
}

function drawSparkline(currentPrice) {
  const canvas = document.getElementById("sparkline");
  const ctx = canvas.getContext("2d");
  canvas.width = canvas.offsetWidth * window.devicePixelRatio;
  canvas.height = 60 * window.devicePixelRatio;
  ctx.scale(window.devicePixelRatio, window.devicePixelRatio);

  const W = canvas.offsetWidth;
  const H = 60;
  ctx.clearRect(0, 0, W, H);

  if (priceHistory.length < 2) return;

  const min = Math.min(...priceHistory);
  const max = Math.max(...priceHistory);
  const range = max - min || 1;
  const pad = 6;

  const pts = priceHistory.map((p, i) => ({
    x: (i / (priceHistory.length - 1)) * (W - pad * 2) + pad,
    y: H - pad - ((p - min) / range) * (H - pad * 2),
  }));

  // Gradient fill
  const grad = ctx.createLinearGradient(0, 0, 0, H);
  const isUp = priceHistory[priceHistory.length - 1] >= priceHistory[0];
  grad.addColorStop(0, isUp ? "rgba(0,208,132,0.18)" : "rgba(255,59,92,0.18)");
  grad.addColorStop(1, "rgba(0,0,0,0)");

  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
  ctx.lineTo(pts[pts.length - 1].x, H);
  ctx.lineTo(pts[0].x, H);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();

  // Line
  ctx.beginPath();
  ctx.moveTo(pts[0].x, pts[0].y);
  for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
  ctx.strokeStyle = isUp ? "#00d084" : "#ff3b5c";
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // Current dot
  const last = pts[pts.length - 1];
  ctx.beginPath();
  ctx.arc(last.x, last.y, 3.5, 0, Math.PI * 2);
  ctx.fillStyle = isUp ? "#00d084" : "#ff3b5c";
  ctx.fill();
}

// ── Deep Liquidity ──
function renderLiquidity(levels, price) {
  if (!levels?.liquidity_zones) return;
  const body = document.getElementById("liq-body");
  body.innerHTML = levels.liquidity_zones.map(z => {
    const distPct = z.distance_pct;
    const isAbove = distPct > 0;
    const distClass = isAbove ? "liq-dist pos" : "liq-dist neg";
    const distLabel = (isAbove ? "↑ +" : "↓ ") + distPct.toFixed(2) + "%";
    const isPivot = z.side === "pivot";
    const rowClass = isPivot ? "pivot-row" : "";
    return `
      <tr class="${rowClass}">
        <td class="liq-label">${z.label}</td>
        <td class="liq-price">$${fmt(z.level)}</td>
        <td class="${distClass}">${distLabel}</td>
        <td><span class="strength-pill ${z.strength}">${z.strength}</span></td>
      </tr>`;
  }).join("");
}

// ── Fibonacci ──
function renderFibonacci(levels, price) {
  if (!levels?.fibonacci) return;
  const el = document.getElementById("fib-list");
  const entries = Object.entries(levels.fibonacci).sort((a, b) => b[1] - a[1]);
  const prices = entries.map(e => e[1]);
  const mn = Math.min(...prices);
  const mx = Math.max(...prices);
  const range = mx - mn || 1;

  el.innerHTML = entries.map(([ratio, p]) => {
    const pct = ((p - mn) / range * 100).toFixed(0);
    const isNear = price && Math.abs(p - price) / price < 0.003;
    return `
      <div class="fib-row" ${isNear ? 'style="background:rgba(245,158,11,0.06);border-radius:4px;"' : ""}>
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
    { key: "R3", val: levels.resistance?.[2], type: "r" },
    { key: "R2", val: levels.resistance?.[1], type: "r" },
    { key: "R1", val: levels.resistance?.[0], type: "r" },
    { key: "PP", val: levels.pivot,           type: "p" },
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

// ── News ──
function renderNews(news) {
  if (!Array.isArray(news) || news.length === 0) return;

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
    const showSum = summary && !summary.startsWith(stripHtml(n.title).slice(0, 60));
    return `
      <div class="news-item ${s}" data-sentiment="${s}">
        <div class="ni-top">
          <div class="ni-title">${title}</div>
          <span class="ni-time">${time}</span>
        </div>
        ${showSum ? `<div class="ni-summary">${esc(summary.slice(0, 180))}</div>` : ""}
        <div class="ni-tags">
          <span class="ni-tag ${s}">${s}</span>
          <span class="ni-tag ${imp}">${imp}</span>
          <span class="ni-source">${shortSource(n.source)}</span>
        </div>
      </div>`;
  }).join("");

  applyFilter(activeFilter);
}

// ── News filter ──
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
    const s = el.dataset.sentiment;
    el.style.display = (filter === "all" || s === filter) ? "" : "none";
  });
}

// ── Helpers ──
function fmt(n) {
  if (n == null || isNaN(n)) return "—";
  return Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtShort(n) {
  if (n == null) return "—";
  return Number(n).toFixed(0);
}
function setEl(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}
function esc(str) {
  return String(str || "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}
function stripHtml(str) {
  return String(str || "").replace(/<[^>]*>/g, "").replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&nbsp;/g," ").trim();
}
function dirColor(dir) {
  return dir === "BUY" ? "#00d084" : dir === "SELL" ? "#ff3b5c" : "#f59e0b";
}
function setLive(on) {
  const dot = document.getElementById("live-dot");
  dot.className = "live-dot" + (on ? " on" : "");
}
function shortSource(url) {
  try { return new URL(url).hostname.replace("www.", "").replace("feeds.", ""); }
  catch { return url?.slice(0, 20) || ""; }
}
function relativeTime(str) {
  try {
    const d = new Date(str);
    const diff = Math.floor((Date.now() - d) / 60000);
    if (diff < 1) return "just now";
    if (diff < 60) return diff + "m ago";
    if (diff < 1440) return Math.floor(diff / 60) + "h ago";
    return Math.floor(diff / 1440) + "d ago";
  } catch { return ""; }
}

// ── Start ──
load();
setInterval(load, REFRESH_MS);
