"""Module 1: synthetic order dataset.  Run: python src/data_generator.py"""
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def generate(n=5000, seed=42):
    rng = np.random.default_rng(seed)
    cities = {"Mumbai": 1, "Delhi": 1, "Bengaluru": 1, "Pune": 2, "Jaipur": 2,
              "Lucknow": 2, "Indore": 2, "Patna": 3, "Ranchi": 3, "Guwahati": 3,
              "Bhopal": 3, "Raipur": 3}
    pin_rows = []
    for city, tier in cities.items():
        base = rng.integers(100000, 899999)
        for k in range(5):
            pin_rows.append((str(base + k * 37), city, tier, rng.normal(0, 0.5)))
    pins = pd.DataFrame(pin_rows, columns=["pincode", "city", "city_tier", "pin_risk"])
    idx = rng.integers(0, len(pins), n)
    df = pins.iloc[idx].reset_index(drop=True)

    df["order_id"] = [f"ORD{100000 + i}" for i in range(n)]
    df["order_date"] = pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 330, n), unit="D")
    df["payment_mode"] = rng.choice(["COD", "Prepaid"], n, p=[0.58, 0.42])
    df["order_value"] = np.round(rng.lognormal(7.0, 0.7, n), 0).clip(150, 25000)
    df["discount_pct"] = rng.choice([0, 5, 10, 15, 20, 30, 40], n, p=[.25, .15, .2, .15, .12, .08, .05])
    df["product_category"] = rng.choice(["Fashion", "Electronics", "Beauty", "Home", "Books", "Grocery"], n)
    df["courier_partner"] = rng.choice(["Delhivery", "BlueDart", "Ecom Express", "XpressBees"], n)
    df["previous_orders"] = rng.poisson(2.0, n)
    df["previous_rto_count"] = np.minimum(rng.poisson(0.35, n), df["previous_orders"])
    df["delivery_attempts"] = rng.choice([1, 2, 3], n, p=[.7, .22, .08])
    df["address_quality_score"] = np.round(rng.beta(5, 2, n), 2)
    df["order_hour"] = rng.integers(0, 24, n)

    cod = (df.payment_mode == "COD").astype(float)
    z = (-2.2 + 1.1 * cod + 0.45 * (3 - df.city_tier) * -1 + 0.8 * df.previous_rto_count
         - 1.6 * (df.address_quality_score - 0.7) + 0.03 * df.discount_pct
         + 0.00006 * df.order_value + 0.5 * (df.delivery_attempts - 1)
         + 0.35 * df.product_category.isin(["Electronics", "Fashion"]) + df.pin_risk
         + 0.3 * df.order_hour.isin([0, 1, 2, 3, 4]) - 0.12 * df.previous_orders)
    p = 1 / (1 + np.exp(-z))
    df["is_rto"] = (rng.random(n) < p).astype(int)
    df["customer_phone"] = [str(rng.integers(7000000000, 9999999999)) for _ in range(n)]
    cols = ["order_id", "order_date", "payment_mode", "order_value", "discount_pct", "pincode",
            "city", "city_tier", "product_category", "courier_partner", "previous_orders",
            "previous_rto_count", "delivery_attempts", "address_quality_score", "order_hour", "customer_phone", "is_rto"]
    return df[cols]


if __name__ == "__main__":
    df = generate()
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    path = os.path.join(ROOT, "data", "sample_orders.csv")
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} orders -> {path}")
    print(f"RTO rate: {df.is_rto.mean():.1%}")
    print(df.groupby("payment_mode").is_rto.mean().round(3).to_string())
