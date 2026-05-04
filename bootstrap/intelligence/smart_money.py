"""
Smart Money Intelligence Radar — كاشف المال الذكي المؤسسي

يكشف 5 طبقات:
  1. Liquidity Sweep  — اختراق مستوى ثم ارتداد (Stop Hunt)
  2. COT Positioning  — مراكز المضاربين الكبار vs التجاريين
  3. Volume Delta     — بروكسي الشراء/البيع المؤسسي
  4. Order Blocks     — مناطق الأوامر المؤسسية المخفية
  5. Session Pools    — سيولة الجلسات (Asia/London/NY)
"""

from __future__ import annotations
import time
import math
from typing import Optional


def analyze_smart_money(
    price: float,
    levels: dict,
    market: dict,
    cot_data: dict | None,
    price_history: list[dict],
    signal: dict,
) -> dict:

    signals: list[str] = []
    score = 0.0

    # ── 1. Sweep Detection ─────────────────────────────────────────
    sweep_type, sweep_level, sweep_score, sweep_msg = _detect_sweep(
        price, levels, price_history, market
    )
    if sweep_type:
        signals.append(sweep_msg)
        score += sweep_score

    # ── 2. COT Institutional Bias ──────────────────────────────────
    cot_bias, cot_strength, cot_msg = _analyze_cot(cot_data)
    if cot_msg:
        signals.append(cot_msg)
    score += cot_strength

    # ── 3. Volume Delta Proxy ──────────────────────────────────────
    vol_delta, vol_msg = _volume_delta(market, signal, price_history)
    if vol_msg:
        signals.append(vol_msg)
    if vol_delta in ("POSITIVE", "NEGATIVE"):
        score += 0.12

    # ── 4. Order Block Detection ───────────────────────────────────
    ob_detected, ob_msg = _detect_order_blocks(price, levels, market)
    if ob_msg:
        signals.append(ob_msg)
    if ob_detected:
        score += 0.15

    # ── 5. Momentum Divergence (price vs volume proxy) ─────────────
    div_detected, div_msg = _momentum_divergence(price_history, market, signal)
    if div_msg:
        signals.append(div_msg)
    if div_detected:
        score += 0.10

    # ── Determine Bias ────────────────────────────────────────────
    dir_ = signal.get("direction", "WAIT")
    if sweep_type == "BULLISH_SWEEP":
        bias = "BULLISH"
    elif sweep_type == "BEARISH_SWEEP":
        bias = "BEARISH"
    elif cot_bias != "NEUTRAL":
        bias = cot_bias
    elif dir_ == "BUY":
        bias = "BULLISH"
    elif dir_ == "SELL":
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    # ── Institutional Flow ─────────────────────────────────────────
    momentum = market.get("momentum_pct", 0) or 0
    atr_pct  = market.get("atr_pct", 0) or 0
    vol      = market.get("volatility", 0) or 0

    if sweep_type == "BULLISH_SWEEP":
        flow = "ACCUMULATING"
    elif sweep_type == "BEARISH_SWEEP":
        flow = "DISTRIBUTING"
    elif ob_detected and bias == "BULLISH":
        flow = "BUYING"
    elif ob_detected and bias == "BEARISH":
        flow = "SELLING"
    elif atr_pct > 0.020 and abs(momentum) > 0.002:
        flow = "BUYING" if momentum > 0 else "SELLING"
    elif atr_pct < 0.006:
        flow = "COMPRESSING"
    else:
        flow = "NEUTRAL"

    # ── Liquidity Status ───────────────────────────────────────────
    if sweep_type:
        liq_status = "ENTERED"
        liq_detail = f"Stop sweep triggered institutional entry"
    elif atr_pct > 0.025 and vol > 0.05:
        liq_status = "ENTERING"
        liq_detail = f"ATR {atr_pct*100:.2f}% — institutions stepping in"
    elif atr_pct < 0.007:
        liq_status = "ABSENT"
        liq_detail = "Market compressed — accumulation phase"
    else:
        liq_status = "BUILDING"
        liq_detail = "Pre-move liquidity building"

    # ── COT Alignment ─────────────────────────────────────────────
    if cot_bias != "NEUTRAL":
        cot_align = "ALIGNED" if (
            (cot_bias == "BULLISH" and bias == "BULLISH") or
            (cot_bias == "BEARISH" and bias == "BEARISH")
        ) else "DIVERGENT"
    else:
        cot_align = "NEUTRAL"

    energy = min(max(round(score, 4), 0.0), 1.0)

    # Classify state
    if energy > 0.65:
        state = "ACTIVE"
    elif energy > 0.35:
        state = "BUILDING"
    else:
        state = "CALM"

    return {
        "state":              state,
        "bias":               bias,
        "strength":           energy,
        "institutional_flow": flow,
        "sweep_detected":     sweep_type is not None,
        "sweep_type":         sweep_type,
        "sweep_level":        round(sweep_level, 2) if sweep_level else None,
        "sweep_direction":    "BULLISH" if sweep_type == "BULLISH_SWEEP" else (
                              "BEARISH" if sweep_type == "BEARISH_SWEEP" else None),
        "liquidity_status":   liq_status,
        "liquidity_detail":   liq_detail,
        "volume_delta":       vol_delta,
        "cot_bias":           cot_bias,
        "cot_alignment":      cot_align,
        "order_block_active": ob_detected,
        "signals":            signals[:5],
        "energy":             energy,
    }


# ─────────────────────────────────────────────────────────────────
# SWEEP DETECTION
# ─────────────────────────────────────────────────────────────────

def _detect_sweep(
    price: float,
    levels: dict,
    history: list[dict],
    market: dict,
) -> tuple[str | None, float | None, float, str]:

    if len(history) < 8:
        return None, None, 0.0, ""

    prices = [h["price"] for h in history[-25:] if h.get("price", 0) > 0]
    if len(prices) < 6:
        return None, None, 0.0, ""

    recent   = prices[-4:]
    earlier  = prices[:-4]
    lo_now   = min(recent)
    hi_now   = max(recent)
    lo_prev  = min(earlier)
    hi_prev  = max(earlier)
    cur      = prices[-1]

    resistance = [r for r in (levels.get("resistance") or []) if r and r > 0]
    support    = [s for s in (levels.get("support") or []) if s and s > 0]

    # Check liquidity zones for sweeps too
    for z in (levels.get("liquidity_zones") or []):
        if z.get("strength") in ("extreme", "high"):
            lv = z.get("level", 0)
            if lv and z.get("side") == "support" and lv > 0:
                support.append(lv)
            elif lv and z.get("side") == "resistance" and lv > 0:
                resistance.append(lv)

    # Bullish sweep: dipped below support then recovered
    s_below = [s for s in support if s < price and s > 0]
    if s_below:
        nearest_sup = max(s_below)
        if lo_now < nearest_sup and cur > nearest_sup:
            gap_pct = (cur - lo_now) / cur
            if gap_pct > 0.0005:
                msg = (f"BULLISH SWEEP: Price swept ${nearest_sup:,.2f} support "
                       f"({gap_pct*100:.2f}% wick) — smart money absorbed")
                return "BULLISH_SWEEP", nearest_sup, 0.40, msg

    # Bearish sweep: spiked above resistance then reversed
    r_above = [r for r in resistance if r > price and r > 0]
    if r_above:
        nearest_res = min(r_above)
        if hi_now > nearest_res and cur < nearest_res:
            gap_pct = (hi_now - cur) / cur
            if gap_pct > 0.0005:
                msg = (f"BEARISH SWEEP: Price swept ${nearest_res:,.2f} resistance "
                       f"({gap_pct*100:.2f}% spike) — distribution confirmed")
                return "BEARISH_SWEEP", nearest_res, 0.40, msg

    # Momentum reversal sweep proxy
    momentum = market.get("momentum_pct", 0) or 0
    if lo_now < lo_prev * 0.9995 and momentum > 0.0008:
        msg = f"Micro bullish sweep — lower wick recovered, buyers stepped in"
        return "BULLISH_SWEEP", round(lo_now, 2), 0.18, msg
    if hi_now > hi_prev * 1.0005 and momentum < -0.0008:
        msg = f"Micro bearish sweep — upper wick rejected, sellers defending"
        return "BEARISH_SWEEP", round(hi_now, 2), 0.18, msg

    return None, None, 0.0, ""


# ─────────────────────────────────────────────────────────────────
# COT ANALYSIS
# ─────────────────────────────────────────────────────────────────

def _analyze_cot(cot_data: dict | None) -> tuple[str, float, str | None]:
    if not cot_data:
        return "NEUTRAL", 0.0, None

    specs_net  = cot_data.get("specs_net") or 0
    comm_net   = cot_data.get("commercials_net") or 0

    if specs_net > 180_000:
        bias, strength = "BULLISH", 0.32
        msg = f"COT EXTREME LONG — specs +{specs_net:,} (institutional conviction)"
    elif specs_net > 100_000:
        bias, strength = "BULLISH", 0.22
        msg = f"COT BULLISH — specs net long +{specs_net:,}"
    elif specs_net < -60_000:
        bias, strength = "BEARISH", 0.22
        msg = f"COT BEARISH — specs net short {specs_net:,}"
    elif specs_net < -20_000:
        bias, strength = "BEARISH", 0.12
        msg = f"COT tilting short — specs {specs_net:,}"
    else:
        bias, strength = "NEUTRAL", 0.05
        msg = None

    # Crowded long reversal risk
    if comm_net < -150_000 and bias == "BULLISH":
        strength *= 0.65
        if msg:
            msg += " ⚠ Commercials hedging heavily — reversal risk elevated"

    return bias, strength, msg


# ─────────────────────────────────────────────────────────────────
# VOLUME DELTA PROXY
# ─────────────────────────────────────────────────────────────────

def _volume_delta(
    market: dict,
    signal: dict,
    history: list[dict],
) -> tuple[str, str | None]:

    momentum = market.get("momentum_pct", 0) or 0
    atr_pct  = market.get("atr_pct", 0) or 0
    vol      = market.get("volatility", 0) or 0
    dir_     = signal.get("direction", "WAIT")

    # Velocity of recent moves (acceleration proxy)
    if len(history) >= 6:
        recent_p = [h["price"] for h in history[-6:] if h.get("price", 0) > 0]
        if len(recent_p) >= 4:
            early_move = recent_p[1] - recent_p[0]
            late_move  = recent_p[-1] - recent_p[-2]
            accelerating = abs(late_move) > abs(early_move) * 1.3
        else:
            accelerating = False
    else:
        accelerating = False

    if momentum > 0.003 and atr_pct > 0.015:
        status = "POSITIVE"
        msg = (f"Volume delta POSITIVE — {momentum*100:.2f}% momentum"
               + (" + accelerating" if accelerating else ""))
    elif momentum < -0.003 and atr_pct > 0.015:
        status = "NEGATIVE"
        msg = (f"Volume delta NEGATIVE — sellers {abs(momentum)*100:.2f}%"
               + (" + accelerating" if accelerating else ""))
    elif atr_pct > 0.025:
        status = "EXPANDING"
        msg = f"ATR {atr_pct*100:.2f}% — institutional activity burst"
    elif vol < 0.004 and atr_pct < 0.006:
        status = "COMPRESSED"
        msg = "Volume COMPRESSED — accumulation/distribution in progress"
    elif abs(momentum) < 0.0005:
        status = "NEUTRAL"
        msg = None
    else:
        status = "NEUTRAL"
        msg = None

    return status, msg


# ─────────────────────────────────────────────────────────────────
# ORDER BLOCK DETECTION
# ─────────────────────────────────────────────────────────────────

def _detect_order_blocks(
    price: float,
    levels: dict,
    market: dict,
) -> tuple[bool, str | None]:

    liq_zones = levels.get("liquidity_zones") or []
    atr_pct   = market.get("atr_pct", 0) or 0
    momentum  = market.get("momentum_pct", 0) or 0

    for z in liq_zones:
        if z.get("strength") in ("extreme", "high"):
            dist_pct = abs(z.get("distance_pct", 99))
            label    = z.get("label", "")
            side     = z.get("side", "")
            lv       = z.get("level", 0)

            # Order block = near (within 0.25%) + elevated ATR + directional momentum
            if dist_pct < 0.25 and atr_pct > 0.012:
                if side == "support" and momentum >= 0:
                    return True, (
                        f"Order block ACTIVE: {label} ${lv:,.2f} "
                        f"({dist_pct:.2f}% below) — demand zone absorbing"
                    )
                elif side == "resistance" and momentum <= 0:
                    return True, (
                        f"Order block ACTIVE: {label} ${lv:,.2f} "
                        f"({dist_pct:.2f}% above) — supply zone distributing"
                    )
            elif dist_pct < 0.15:
                return True, (
                    f"Order block PROXIMITY: {label} — institutions at ${lv:,.2f}"
                )

    return False, None


# ─────────────────────────────────────────────────────────────────
# MOMENTUM DIVERGENCE
# ─────────────────────────────────────────────────────────────────

def _momentum_divergence(
    history: list[dict],
    market: dict,
    signal: dict,
) -> tuple[bool, str | None]:
    """
    Detects hidden divergence: price makes new high/low but
    momentum (ATR/vol) is contracting — smart money is not participating.
    """
    if len(history) < 12:
        return False, None

    prices  = [h["price"] for h in history[-12:] if h.get("price", 0) > 0]
    if len(prices) < 8:
        return False, None

    first_half  = prices[:len(prices)//2]
    second_half = prices[len(prices)//2:]

    price_up   = max(second_half) > max(first_half) * 1.0005
    price_down = min(second_half) < min(first_half) * 0.9995

    atr_pct = market.get("atr_pct", 0) or 0
    vol     = market.get("volatility", 0) or 0

    # Bearish divergence: price higher, volume contracting
    if price_up and atr_pct < 0.008:
        return True, "⚠ Bearish divergence: price up but volume thin — smart money not buying"

    # Bullish divergence: price lower, volume contracting
    if price_down and atr_pct < 0.008:
        return True, "✓ Bullish divergence: price dipped but volume weak — sellers exhausted"

    return False, None
