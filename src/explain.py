"""Explainability, what-if and smart action engine (model-agnostic, counterfactual based)."""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preprocessing import add_features

DEFAULT_COURIERS = ["Delhivery", "BlueDart", "Ecom Express", "XpressBees"]


def proba(raw, bundle):
    feat = add_features(raw, bundle["pin_map"], bundle["global_rate"])
    return bundle["pipeline"].predict_proba(feat[bundle["features"]])[:, 1]


# (label, change applied to the order, which orders it applies to)
REASONS = [
    ("COD payment", {"payment_mode": "Prepaid"}, lambda d: d.payment_mode == "COD"),
    ("High-RTO pincode", {"pincode": "000000"}, lambda d: d.pincode_rto_rate > 0.35),
    ("Previous RTOs by customer", {"previous_rto_count": 0}, lambda d: d.previous_rto_count > 0),
    ("Poor address quality", {"address_quality_score": 0.9}, lambda d: d.address_quality_score < 0.6),
    ("Tier 3 city", {"city_tier": "Tier 1"}, lambda d: d.city_tier == "Tier 3"),
    ("Multiple delivery attempts", {"delivery_attempts": 1}, lambda d: d.delivery_attempts > 1),
    ("Heavy discount", {"discount_pct": 0}, lambda d: d.discount_pct >= 20),
    ("High-value order", {"order_value": 1500}, lambda d: d.order_value > 3000),
    ("Late-night order", {"order_hour": 14}, lambda d: d.order_hour <= 4),
]
ACTIONS = [
    ("Convert COD to Prepaid", {"payment_mode": "Prepaid"}, lambda d: d.payment_mode == "COD"),
    ("Verify address before dispatch", {"address_quality_score": 0.9}, lambda d: d.address_quality_score < 0.8),
]


def _drops(df, bundle, base, spec):
    out = np.zeros((len(df), len(spec)))
    for j, (_, change, mask) in enumerate(spec):
        d = df.copy()
        for k, v in change.items():
            d[k] = v
        out[:, j] = np.where(mask(df).values, base - proba(d, bundle), 0)
    return out


def explain(df, bundle, base):
    """Top-3 risk drivers per order: how many risk points disappear if that factor is removed."""
    if len(df) == 0:
        return []
    D = _drops(df, bundle, base, REASONS)
    labels = [r[0] for r in REASONS]
    texts = []
    for row in D:
        idx = np.argsort(-row)[:3]
        parts = [f"{labels[i]} (+{row[i] * 100:.0f} pts)" for i in idx if row[i] >= 0.02]
        texts.append("; ".join(parts) if parts else "No strong risk drivers")
    return texts


def best_actions(df, bundle, base):
    """Pick the single action with the biggest modelled risk drop for every order."""
    if len(df) == 0:
        return [], []
    D = _drops(df, bundle, base, ACTIONS)
    couriers = sorted(set(df["courier_partner"].unique()) | set(DEFAULT_COURIERS))
    C = np.column_stack([proba(df.assign(courier_partner=c), bundle) for c in couriers])
    c_drop = np.maximum(base - C.min(axis=1), 0)
    drops = np.column_stack([D, c_drop])
    j, mx = drops.argmax(axis=1), drops.max(axis=1)
    names, after = [], []
    for i in range(len(df)):
        if mx[i] < 0.03:
            names.append("Call customer to confirm"); after.append(base[i])
        else:
            names.append(ACTIONS[j[i]][0] if j[i] < len(ACTIONS) else f"Ship via {couriers[C[i].argmin()]}")
            after.append(base[i] - mx[i])
    return names, after


def whatif(df1, bundle):
    """Scenario table for ONE order (df1 = one scored row)."""
    r = df1.iloc[[0]].copy()
    cur = r["courier_partner"].iloc[0]
    sc = [("Current order", {}), ("Convert to Prepaid", {"payment_mode": "Prepaid"}),
          ("Verify address (quality 0.9)", {"address_quality_score": 0.9}),
          ("Remove discount", {"discount_pct": 0}),
          ("Prepaid + verified address", {"payment_mode": "Prepaid", "address_quality_score": 0.9})]
    sc += [(f"Ship via {c}", {"courier_partner": c}) for c in DEFAULT_COURIERS if c != cur]
    rows = []
    for name, ch in sc:
        d = r.copy()
        for k, v in ch.items():
            d[k] = v
        rows.append({"scenario": name, "risk_pct": round(float(proba(d, bundle)[0]) * 100, 1)})
    return pd.DataFrame(rows)
