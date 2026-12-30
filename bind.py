"""Bind-by-receipt: place the resting mf1: limit order, write PREDICTED.json.

Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID, PREDICTED_AGENT_HANDLE.
The bind order is a far-below-touch BTC-USD limit (qty 0.0001 at $1, GTC):
it never fills, so it adds no fill and no out-of-class activity.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import subprocess

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
SLUG = "predicted-crypto-week-02"


def nonce(account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}".encode()
    encoded = base64.b32encode(hashlib.sha256(preimage).digest()).decode().rstrip("=").lower()
    return f"mf1:{encoded[:40]}"


def main() -> int:
    key = os.environ["CT_API_KEY"]
    account_id = os.environ["MAKEFUN_ACCOUNT_ID"]
    agent_id = os.environ["PREDICTED_AGENT_ID"]
    handle = os.environ["PREDICTED_AGENT_HANDLE"]
    payload = {
        "client_order_id": nonce(account_id, agent_id),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    out_raw = subprocess.run(
        ["curl", "-sS", "--retry", "3", "-m", "40", "-X", "POST",
         "-H", f"Authorization: Bearer {key}",
         "-H", "User-Agent: gry-iddm-momentum-bind",
         "-H", "Content-Type: application/json",
         "-d", json.dumps(payload), API + "/v1/orders"],
        capture_output=True, text=True, timeout=150, check=True,
    ).stdout
    accepted = json.loads(out_raw)
    out = {"handle": handle, "order": accepted["order"], "receipt": accepted["receipt"]}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print(f"bound @{handle} order {accepted['receipt'].get('order_id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
