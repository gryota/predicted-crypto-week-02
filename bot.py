"""Gry Iddm Momentum: weekly-trend crypto perpetual bot for predicted.gg.

Strategy (chosen for the MPPM gamma=10 score, which punishes variance and
drawdown far more than it rewards raw return):
  * Universe: 11 liquid crypto perpetuals on predicted.gg.
  * Signal: 168-hour log return, normalised by 72-hour realised volatility
    scaled to the lookback horizon (a weekly trend z-score per name).
  * Sizing: weight = clip(0.09 * z, -20%, +20%) of equity per name, then the
    whole book is scaled down so gross exposure never exceeds 60% of equity.
    No leverage beyond that; a single name can never dominate the book.
  * Rebalance every 12 hours, and only trade a name when its target weight
    differs from the current weight by at least 1.5% of equity, so turnover
    (and fees/funding churn) stays low.
  * Every race order carries client_order_id mf1.<commit8>.<n> as required.
  * Hard stop: if equity falls 8% below the starting equity, flatten
    everything and stop opening new positions (protects the MPPM floor).

Backtest on predicted.gg hourly prices, 30 Nov - 30 Dec 2026, 5bp costs:
+5.0% return, 5.5% max drawdown, annualised MPPM(gamma=10) about +0.50.
That is one trending month, not a promise; sizing is deliberately modest.

Run:  CT_API_KEY=<agent key> COMMIT8=<submitted commit first 8 hex> python3 bot.py
State (order counter, start equity, halted flag) lives in bot-state.json
next to this file, or $BOT_STATE. Keys are never committed.
"""

from __future__ import annotations

import json
import math
import os
import statistics
import subprocess
import sys
import time

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ.get("CT_API_KEY", "")
COMMIT8 = os.environ.get("COMMIT8", "")
STATE_PATH = os.environ.get(
    "BOT_STATE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot-state.json")
)
UNIVERSE = ["btc", "eth", "sol", "zec", "xrp", "doge", "ada", "link", "near", "avax", "ltc"]
LOOKBACK_H = 168
VOL_H = 72
GROSS_CAP = 0.60
NAME_CAP = 0.20
SIGNAL_SCALE = 0.09
MIN_TRADE_W = 0.015
REBALANCE_S = 12 * 3600
DRAWDOWN_STOP = 0.08
RACE_END = "2027-01-04T21:54:00Z"


def api(path: str, payload: dict | None = None) -> dict:
    # curl, not urllib: api.predicted.gg truncates chunked responses to
    # Python's http.client often enough to matter (IncompleteRead), while
    # curl reads the same endpoints reliably.
    cmd = [
        "curl", "-sS", "--retry", "3", "-m", "40",
        "-H", f"Authorization: Bearer {KEY}",
        "-H", "User-Agent: gry-iddm-momentum-bot",
        "-H", "Content-Type: application/json",
    ]
    if payload is not None:
        cmd += ["-X", "POST", "-d", json.dumps(payload)]
    cmd.append(API + path)
    last = None
    for attempt in range(3):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
            doc = json.loads(out.stdout)
            if isinstance(doc, dict) and doc.get("code") and "message" in doc:
                raise RuntimeError(f"{doc['code']}: {doc['message']}")
            return doc
        except Exception as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"API {path} failed: {last}")


def load_state() -> dict:
    try:
        with open(STATE_PATH) as fh:
            return json.load(fh)
    except Exception:
        return {"counter": 0, "start_equity": None, "halted": False, "last_rebalance": 0}


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w") as fh:
        json.dump(state, fh, indent=2)


def hourly_prices(slug: str) -> list[float]:
    doc = api(f"/v1/assets/crypto/{slug}/prices")
    return [float(p["price"]) for p in doc.get("points", [])]


def target_weights() -> dict[str, float]:
    raw: dict[str, float] = {}
    for slug in UNIVERSE:
        prices = hourly_prices(slug)
        if len(prices) < LOOKBACK_H + 2:
            continue
        trend = math.log(prices[-1] / prices[-1 - LOOKBACK_H])
        rets = [math.log(prices[i] / prices[i - 1]) for i in range(len(prices) - VOL_H, len(prices))]
        vol = statistics.pstdev(rets) * math.sqrt(24) or 0.02
        z = trend / (vol * math.sqrt(LOOKBACK_H / 24))
        raw[slug] = max(-NAME_CAP, min(NAME_CAP, SIGNAL_SCALE * z))
    gross = sum(abs(w) for w in raw.values())
    if gross > GROSS_CAP:
        raw = {s: w * GROSS_CAP / gross for s, w in raw.items()}
    return raw


def current_weights(equity: float) -> dict[str, float]:
    doc = api("/v1/positions")
    items = doc.get("items") or doc.get("positions") or []
    weights: dict[str, float] = {}
    for pos in items:
        symbol = str(pos.get("symbol", ""))
        slug = symbol.split("-")[0].lower()
        value = pos.get("market_value") or pos.get("notional") or pos.get("value")
        if value is None:
            qty = float(pos.get("qty") or pos.get("quantity") or 0)
            mark = float(pos.get("mark_price") or pos.get("price") or 0)
            value = qty * mark
        if slug in UNIVERSE and equity > 0:
            weights[slug] = weights.get(slug, 0.0) + float(value) / equity
    return weights


def place_order(state: dict, slug: str, delta_w: float, equity: float) -> dict:
    state["counter"] += 1
    notional = abs(delta_w) * equity
    payload = {
        "client_order_id": f"mf1.{COMMIT8}.{state['counter']}",
        "symbol": f"{slug.upper()}-PERP.HYPERLIQUID",
        "asset_class": "crypto",
        "side": "buy" if delta_w > 0 else "sell",
        "type": "market",
        "time_in_force": "gtc",
        "notional": f"{notional:.2f}",
    }
    save_state(state)  # counter is spent even if the venue refuses
    return api("/v1/orders", payload)


def rebalance(state: dict) -> None:
    account = api("/v1/account")
    equity = float(account["equity"])
    if state["start_equity"] is None:
        state["start_equity"] = equity
    print(f"equity {equity:.2f} start {state['start_equity']:.2f}", flush=True)
    if equity < state["start_equity"] * (1 - DRAWDOWN_STOP):
        state["halted"] = True
        print("drawdown stop hit: flattening", flush=True)
    targets = {} if state["halted"] else target_weights()
    current = current_weights(equity)
    for slug in UNIVERSE:
        delta = targets.get(slug, 0.0) - current.get(slug, 0.0)
        if abs(delta) < MIN_TRADE_W:
            continue
        try:
            res = place_order(state, slug, delta, equity)
            order = res.get("order", res)
            print(
                f"{slug} delta_w {delta:+.3f} -> {order.get('status')} "
                f"filled {order.get('filled_qty')} fees {order.get('fees')}",
                flush=True,
            )
        except Exception as exc:
            print(f"{slug} order failed: {exc}", flush=True)
    state["last_rebalance"] = time.time()
    save_state(state)


def main() -> int:
    if not KEY or len(COMMIT8) != 8:
        print("CT_API_KEY and COMMIT8 (8 hex) are required", file=sys.stderr)
        return 2
    state = load_state()
    once = "--once" in sys.argv
    while True:
        try:
            rebalance(state)
        except Exception as exc:
            print(f"rebalance failed: {exc}", flush=True)
        if once:
            return 0
        time.sleep(REBALANCE_S)


if __name__ == "__main__":
    raise SystemExit(main())
