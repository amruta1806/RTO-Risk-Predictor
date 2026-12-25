"""Fake / suspicious order detector: Isolation Forest + business rules."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

NUMS = ["order_value", "order_hour", "discount_pct", "address_quality_score", "previous_orders",
        "previous_rto_count", "phone_orders"]


def detect(s):
    d = s.copy()
    ph = d["customer_phone"].astype(str)
    d["phone_orders"] = np.where(ph.str.len() >= 8, ph.map(ph.value_counts()), 1)
    X = d[NUMS].astype(float).values
    raw = -IsolationForest(n_estimators=150, contamination=0.05, random_state=42).fit(X).score_samples(X)
    d["fraud_score"] = (pd.Series(raw, index=d.index).rank(pct=True) * 100).round(0).astype(int)
    cod = d.payment_mode == "COD"
    rules = [
        ((d.phone_orders >= 3), lambda r: f"Same phone on {int(r.phone_orders)} orders"),
        ((cod & (d.order_hour <= 4) & (d.order_value > 3000)), lambda r: "Late-night high-value COD"),
        ((cod & (d.discount_pct >= 30) & (d.previous_orders == 0)), lambda r: "Heavy discount, first-time COD buyer"),
        ((d.address_quality_score < 0.3), lambda r: "Very poor address quality"),
        ((d.previous_rto_count >= 2), lambda r: "Repeat RTO customer"),
    ]
    n_rules = sum(m.astype(int) for m, _ in rules)
    texts = []
    for i in range(len(d)):
        r = d.iloc[i]
        parts = [f(r) for m, f in rules if m.iloc[i]]
        if r.fraud_score >= 95:
            parts.append("Statistical outlier")
        texts.append("; ".join(parts) if parts else "-")
    d["fraud_reasons"] = texts
    d["fraud_flag"] = np.where((n_rules >= 2) | (d.fraud_score >= 97), "Suspicious",
                               np.where((n_rules >= 1) | (d.fraud_score >= 90), "Watch", "Normal"))
    return d
