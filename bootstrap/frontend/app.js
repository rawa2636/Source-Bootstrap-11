const REFRESH_MS = 6000;

async function load() {
  try {
    const res = await fetch("/intelligence");
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    render(data);
    setLive(true);
  } catch (e) {
    setLive(false);
    console.error("Failed to load intelligence:", e);
  }
}

function render(data) {
  const { signal, market, news, sentiment, correlation } = data;

  // Signal
  const dir = signal.direction;
  const dirEl = document.getElementById("direction");
  dirEl.textContent = dir;
  dirEl.className = "direction " + dir;

  const panel = document.getElementById("signal-panel");
  panel.style.borderColor = dir === "BUY" ? "#22c55e" : dir === "SELL" ? "#ef4444" : "#f59e0b";

  document.getElementById("score").textContent = signal.score;
  document.getElementById("confidence").textContent =
    signal.confidence != null ? (signal.confidence * 100).toFixed(0) + "%" : "—";
  document.getElementById("price").textContent =
    market.xauusd ? "$" + Number(market.xauusd).toLocaleString("en-US", { maximumFractionDigits: 2 }) : "—";

  // Market meta
  document.getElementById("volatility").textContent =
    market.volatility != null ? (market.volatility * 100).toFixed(1) + "%" : "—";
  document.getElementById("mkt-source").textContent = market.source || "—";
  document.getElementById("usd-weakness").textContent =
    correlation?.usd_weakness === 1 ? "Yes" : "No";

  const sl = sentiment?.label || "neutral";
  const slEl = document.getElementById("sentiment-label");
  slEl.textContent = sl.charAt(0).toUpperCase() + sl.slice(1);
  slEl.style.color = sl === "bullish" ? "var(--bullish)" : sl === "bearish" ? "var(--bearish)" : "var(--neutral)";

  // Adaptive weights
  const weights = signal.weights_used || {};
  const wEl = document.getElementById("weights");
  wEl.innerHTML = Object.entries(weights).map(([k, v]) => `
    <div class="weight-row">
      <span class="weight-key">${k}</span>
      <div class="weight-bar-wrap">
        <div class="weight-bar" style="width:${Math.round(v * 100)}%"></div>
      </div>
      <span class="weight-pct">${(v * 100).toFixed(1)}%</span>
    </div>
  `).join("");

  // News count
  const count = Array.isArray(news) ? news.length : (data.news_count || 0);
  document.getElementById("news-count").textContent = count ? `(${count})` : "";

  // News feed
  if (Array.isArray(news) && news.length > 0) {
    document.getElementById("news-feed").innerHTML = news.map(n => {
      const s = (n.sentiment || "neutral").toLowerCase();
      const imp = (n.impact || "low").toLowerCase();
      return `
        <div class="news-item ${s}">
          <div class="news-title">${escape(n.title)}</div>
          ${n.summary ? `<div class="news-summary">${escape(n.summary)}</div>` : ""}
          <div class="news-tags">
            <span class="tag ${s}">${s}</span>
            <span class="tag ${imp}">${imp} impact</span>
          </div>
        </div>`;
    }).join("");
  }

  document.getElementById("last-updated").textContent =
    "Updated " + new Date().toLocaleTimeString();
}

function escape(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function setLive(isLive) {
  const dot = document.getElementById("live-dot");
  if (isLive) dot.classList.add("live");
  else dot.classList.remove("live");
}

load();
setInterval(load, REFRESH_MS);
