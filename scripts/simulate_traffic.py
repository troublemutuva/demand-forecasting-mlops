"""Send realistic prediction traffic so Grafana panels fill up (stdlib only).

python scripts/simulate_traffic.py --n 300            # normal traffic
python scripts/simulate_traffic.py --n 300 --drift    # shifted inputs -> PSI alert
"""
import argparse
import json
import math
import random
import time
import urllib.request

CATEGORIES = ["Canned Tuna", "Frozen Seafood", "Packaged Groceries",
              "Medical Supplies", "Pet Food", "Cold-Chain Logistics"]
REGIONS = ["Port Louis", "Curepipe", "Flacq", "Grand Baie", "Mahebourg"]
BASE = {"Canned Tuna": 1200, "Frozen Seafood": 700, "Packaged Groceries": 2000,
        "Medical Supplies": 500, "Pet Food": 400, "Cold-Chain Logistics": 900}
REGION_MULT = {"Port Louis": 1.4, "Curepipe": 1.1, "Flacq": 0.8,
               "Grand Baie": 1.0, "Mahebourg": 0.7}
PRICE = {"Canned Tuna": 85, "Frozen Seafood": 320, "Packaged Groceries": 150,
         "Medical Supplies": 450, "Pet Food": 260, "Cold-Chain Logistics": 1200}


def make(drift: bool) -> dict:
    cat, region = random.choice(CATEGORIES), random.choice(REGIONS)
    week = random.randint(1, 52)
    season = 1 + 0.12 * math.sin(2 * math.pi * week / 52)
    lag = BASE[cat] * REGION_MULT[region] * season * random.lognormvariate(0, 0.1)
    lag *= 2.5 if drift else 1
    tourism = 70 + 25 * math.cos(2 * math.pi * (week - 2) / 52) + random.gauss(0, 4)
    return {
        "category": cat, "region": region, "week_of_year": week,
        "tourism_index": round(random.uniform(25, 40) if drift else min(max(tourism, 20), 120), 1),
        "price_mur": round(PRICE[cat] * random.uniform(0.95, 1.05) * (1.4 if drift else 1), 2),
        "promo": int(random.random() < 0.15),
        "lag_1": round(lag, 1), "lag_4": round(lag * random.uniform(0.9, 1.1), 1),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--sleep", type=float, default=0.05)
    ap.add_argument("--drift", action="store_true")
    a = ap.parse_args()
    ok = 0
    for _ in range(a.n):
        req = urllib.request.Request(
            f"{a.url}/predict", data=json.dumps(make(a.drift)).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            ok += r.status == 200
        time.sleep(a.sleep)
    print(f"{ok}/{a.n} requests OK (drift={a.drift})")


if __name__ == "__main__":
    main()
