"""
Real backtester for the gold intelligence signal.

Method (no look-ahead, fully deterministic):
  for each day t in the historical dataset:
      use only data through close(t-1)  →  produce a signal
      if signal != WAIT:
          enter at open(t)
          set SL / TP1 at ±(atr_mult × ATR14)
          walk forward up to `horizon` bars until SL or TP1 is hit
          mark win = (TP1 hit before SL)
"""

import os
import sys
from dataclasses import dataclass, field, asdict
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from intelligence.historical_data import aligned_dataset  # noqa: E402
from intelligence.mode_manager import get_mode_config      # noqa: E402
from logging_config import get_logger                       # noqa: E402

log = get_logger("backtester")

BUY_THRESHOLD  = 0.35
SELL_THRESHOLD = -0.35

W_USD      = 0.20
W_MOMENTUM = 0.10
W_YIELDS   = 0.12
W_RISK     = 0.10


@dataclass
class Trade:
    entry_date: str
    direction: str
    entry: float
    sl: float
    tp1: float
    exit_date: Optional[str] = None
    exit: Optional[float] = None
    win: Optional[bool] = None
    bars_held: int = 0
    score: float = 0.0
    factors: dict = field(default_factory=dict)
    R: float = 0.0


def _wilder_atr(bars: list[dict], period: int = 14) -> Optional[float]:
    if len(bars) < period + 1:
        return None
    trs = []
    prev_c = bars[0]["c"]
    for b in bars[1:]:
        tr = max(b["h"] - b["l"], abs(b["h"] - prev_c), abs(b["l"] - prev_c))
        trs.append(tr)
        prev_c = b["c"]
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


def _signal_at(rows: list[dict], i: int, factor_mask: dict) -> tuple[float, dict]:
    if i < 20:
        return 0.0, {}

    gold_bars = [r["gold"] for r in rows[max(0, i - 25):i]]
    atr = _wilder_atr(gold_bars, period=14)
    last_close = rows[i - 1]["gold"]["c"]
    if atr is None or last_close <= 0:
        return 0.0, {}

    factors = {}
    score = 0.0

    if factor_mask.get("usd", True):
        prev_dxy = rows[i - 2].get("dxy") if i >= 2 else None
        cur_dxy  = rows[i - 1].get("dxy")
        if prev_dxy and cur_dxy:
            dxy_chg = (cur_dxy - prev_dxy) / prev_dxy
            usd_weak = 1 if dxy_chg < -0.0005 else 0
            score += usd_weak * W_USD
            factors["usd_weakness"] = usd_weak
            factors["dxy_change_pct"] = round(dxy_chg, 6)

    if factor_mask.get("momentum", True):
        prev_close = rows[i - 21]["gold"]["c"] if i >= 21 else last_close
        if prev_close > 0:
            mom_pct = (last_close - prev_close) / prev_close
            mom_dir = 1 if mom_pct > 0.001 else (-1 if mom_pct < -0.001 else 0)
            score += mom_dir * W_MOMENTUM
            factors["momentum"] = mom_dir
            factors["momentum_pct"] = round(mom_pct, 6)

    if factor_mask.get("yields", True):
        prev_tnx = rows[i - 2].get("tnx") if i >= 2 else None
        cur_tnx  = rows[i - 1].get("tnx")
        if prev_tnx and cur_tnx and prev_tnx > 0:
            yc = (cur_tnx - prev_tnx) / prev_tnx
            if yc < -0.005:
                yld_strength = min(1.0, abs(yc) * 50)
                score += W_YIELDS * yld_strength
                factors["yield_signal"] = "BULLISH_GOLD"
            elif yc > 0.005:
                yld_strength = min(1.0, abs(yc) * 50)
                score -= W_YIELDS * yld_strength
                factors["yield_signal"] = "BEARISH_GOLD"
            factors["yield_change_pct"] = round(yc, 6)

    if factor_mask.get("vix", True):
        prev_vix = rows[i - 2].get("vix") if i >= 2 else None
        cur_vix  = rows[i - 1].get("vix")
        if cur_vix:
            vix_chg = ((cur_vix - prev_vix) / prev_vix) if (prev_vix and prev_vix > 0) else 0
            if cur_vix >= 25 or vix_chg > 0.10:
                rr = min(1.0, max((cur_vix - 20) / 15, vix_chg * 5))
                score += W_RISK * rr
                factors["risk_regime"] = "RISK_OFF"
            elif cur_vix <= 15 and vix_chg < 0:
                rr = min(1.0, (15 - cur_vix) / 10)
                score -= W_RISK * rr
                factors["risk_regime"] = "RISK_ON"
            factors["vix"] = cur_vix

    score = max(-1.0, min(1.0, score))
    factors["atr"] = round(atr, 4)
    factors["score"] = round(score, 4)
    return score, factors


def _walk_forward(rows: list[dict], start_i: int, direction: str,
                  entry: float, sl: float, tp1: float, horizon: int) -> tuple[Optional[bool], int, str, float]:
    end = min(len(rows), start_i + horizon)
    for j in range(start_i, end):
        bar = rows[j]["gold"]
        if direction == "BUY":
            if bar["l"] <= sl:
                return False, j - start_i + 1, rows[j]["date"], sl
            if bar["h"] >= tp1:
                return True, j - start_i + 1, rows[j]["date"], tp1
        else:
            if bar["h"] >= sl:
                return False, j - start_i + 1, rows[j]["date"], sl
            if bar["l"] <= tp1:
                return True, j - start_i + 1, rows[j]["date"], tp1
    final = rows[end - 1]["gold"]["c"]
    return None, end - start_i, rows[end - 1]["date"], final


def run_backtest(
    mode: str = "DAILY",
    rng: str = "2y",
    horizon: int = 10,
    factor_mask: Optional[dict] = None,
    force_refresh: bool = False,
) -> dict:
    cfg = get_mode_config(mode)
    atr_mult = cfg["atr_mult"]
    rr_target = cfg.get("rr_target", 1.5)
    factor_mask = factor_mask or {"usd": True, "momentum": True, "yields": True, "vix": True}

    rows = aligned_dataset(rng=rng, force=force_refresh)
    if len(rows) < 40:
        return {
            "error": "insufficient_history",
            "rows_available": len(rows),
        }

    trades: list[Trade] = []
    for i in range(20, len(rows) - 1):
        score, factors = _signal_at(rows, i, factor_mask)
        if abs(score) < BUY_THRESHOLD * 0.999:
            continue
        atr = factors.get("atr")
        if not atr:
            continue
        direction = "BUY" if score > 0 else "SELL"
        entry_bar = rows[i]["gold"]
        entry = entry_bar["o"]
        if direction == "BUY":
            sl  = entry - atr_mult * atr * 0.55
            tp1 = entry + atr_mult * atr * 0.55 * rr_target
        else:
            sl  = entry + atr_mult * atr * 0.55
            tp1 = entry - atr_mult * atr * 0.55 * rr_target

        win, bars_held, exit_date, exit_px = _walk_forward(
            rows, i, direction, entry, sl, tp1, horizon
        )
        risk = abs(entry - sl)
        reward = abs(exit_px - entry)
        if win is True:
            R = reward / risk if risk > 0 else 0
        elif win is False:
            R = -1.0
        else:
            R = (reward / risk) if (
                risk > 0 and (
                    (direction == "BUY"  and exit_px > entry) or
                    (direction == "SELL" and exit_px < entry)
                )
            ) else -(reward / risk if risk > 0 else 0)

        trades.append(Trade(
            entry_date=rows[i]["date"],
            direction=direction,
            entry=round(entry, 2),
            sl=round(sl, 2),
            tp1=round(tp1, 2),
            exit_date=exit_date,
            exit=round(exit_px, 2),
            win=win,
            bars_held=bars_held,
            score=score,
            factors=factors,
            R=round(R, 4),
        ))

    return _summarize(trades, mode, cfg, horizon, factor_mask, len(rows))


def _summarize(trades: list[Trade], mode: str, cfg: dict, horizon: int,
               factor_mask: dict, rows: int) -> dict:
    total = len(trades)
    if total == 0:
        return {
            "mode": mode, "config": cfg, "horizon_bars": horizon,
            "factor_mask": factor_mask, "rows_used": rows,
            "trades": 0, "metrics": {}, "by_direction": {}, "sample": [],
        }

    decided = [t for t in trades if t.win is not None]
    wins = sum(1 for t in decided if t.win)
    losses = sum(1 for t in decided if not t.win)
    open_trades = total - len(decided)

    win_rate = wins / len(decided) if decided else 0
    sum_R = sum(t.R for t in trades)
    avg_R = sum_R / total
    gross_win  = sum(t.R for t in trades if t.R > 0)
    gross_loss = -sum(t.R for t in trades if t.R < 0)
    profit_factor = (gross_win / gross_loss) if gross_loss > 0 else None

    cum = 0.0
    peak = 0.0
    max_dd = 0.0
    equity_curve = []
    for t in trades:
        cum += t.R
        peak = max(peak, cum)
        dd = peak - cum
        max_dd = max(max_dd, dd)
        equity_curve.append(round(cum, 4))

    by_dir = {}
    for d in ("BUY", "SELL"):
        sub = [t for t in trades if t.direction == d and t.win is not None]
        if sub:
            w = sum(1 for t in sub if t.win)
            by_dir[d] = {
                "trades": len(sub),
                "wins": w,
                "win_rate": round(w / len(sub), 4),
                "avg_R": round(sum(t.R for t in sub) / len(sub), 4),
            }

    return {
        "mode": mode,
        "config": cfg,
        "horizon_bars": horizon,
        "factor_mask": factor_mask,
        "rows_used": rows,
        "trades": total,
        "metrics": {
            "decided": len(decided),
            "open_at_horizon": open_trades,
            "wins": wins,
            "losses": losses,
            "win_rate": round(win_rate, 4),
            "expectancy_R": round(avg_R, 4),
            "total_R": round(sum_R, 4),
            "max_drawdown_R": round(max_dd, 4),
            "profit_factor": round(profit_factor, 4) if profit_factor is not None else None,
            "best_R": round(max((t.R for t in trades), default=0), 4),
            "worst_R": round(min((t.R for t in trades), default=0), 4),
        },
        "by_direction": by_dir,
        "equity_curve": equity_curve,
        "sample": [asdict(t) for t in trades[-5:]],
    }


def factor_attribution(mode: str = "DAILY", rng: str = "2y", horizon: int = 10) -> dict:
    full = run_backtest(mode=mode, rng=rng, horizon=horizon)
    if full.get("error"):
        return full

    base_wr = full["metrics"]["win_rate"]
    base_R  = full["metrics"]["total_R"]

    out = {"baseline": full["metrics"], "ablations": {}}
    for factor in ("usd", "momentum", "yields", "vix"):
        mask = {"usd": True, "momentum": True, "yields": True, "vix": True}
        mask[factor] = False
        bt = run_backtest(mode=mode, rng=rng, horizon=horizon, factor_mask=mask)
        m = bt["metrics"]
        out["ablations"][factor] = {
            "win_rate":   m.get("win_rate", 0),
            "delta_win_rate": round(base_wr - m.get("win_rate", 0), 4),
            "total_R":    m.get("total_R", 0),
            "delta_total_R": round(base_R - m.get("total_R", 0), 4),
            "trades": bt.get("trades"),
            "decided": m.get("decided"),
            "trade_count_delta": (bt.get("trades") or 0) - full["trades"],
        }
    return out
