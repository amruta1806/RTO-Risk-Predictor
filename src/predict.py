"""Module 4: risk scoring + explanations + suggested actions.  Run: python src/predict.py"""
import os, sys
import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from explain import best_actions, explain
from preprocessing import add_features, clean

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(ROOT, "models", "rto_model.joblib")
LOW_MAX, HIGH_MIN = 0.25, 0.50


def load_bundle(path=MODEL_PATH):
    return joblib.load(path)


def risk_level(p):
    return "High" if p >= HIGH_MIN else ("Medium" if p >= LOW_MAX else "Low")


def suggest(row):
    lvl = row["risk_level"]
    if lvl == "Low":
        return "Ship normally"
    acts = []
    if row["payment_mode"] == "COD":
        acts.append("Convert COD to prepaid (offer 5% discount) or take partial advance")
    if row["address_quality_score"] < 0.6:
        acts.append("Verify address via call/WhatsApp before dispatch")
    if row["previous_rto_count"] > 0:
        acts.append("Require OTP/confirmation; repeat RTO customer")
    if row["pincode_rto_rate"] > 0.40:
        acts.append("High-RTO pincode: use best-performing courier")
    if row["order_value"] > 3000:
        acts.append("High-value order: manual review")
    if lvl == "High":
        acts.insert(0, "Call customer to confirm order")
    elif not acts:
        acts.append("Send WhatsApp/SMS confirmation")
    return "; ".join(acts)


def score_orders(df, bundle, pincode_benchmarks=None):
    raw = clean(df)
    pin_map, global_rate = bundle["pin_map"], bundle["global_rate"]
    benchmark_map = {str(pin).zfill(6): float(rate) for pin, rate in (pincode_benchmarks or {}).items()}
    if benchmark_map:
        pin_map = benchmark_map
        global_rate = float(np.mean(list(benchmark_map.values())))
    feat = add_features(raw, pin_map, global_rate)
    out = raw.copy()
    out["pincode_rto_rate"] = feat["pincode_rto_rate"]
    out["pincode_rate_source"] = np.where(
        out["pincode"].isin(benchmark_map),
        "Uploaded benchmark",
        "Uploaded benchmark average" if benchmark_map else "Model training baseline",
    )
    p = bundle["pipeline"].predict_proba(feat[bundle["features"]])[:, 1]
    out["rto_probability"] = p.round(4)
    out["risk_level"] = out["rto_probability"].map(risk_level)
    out["reasons"] = explain(out, bundle, p)
    ba, after = best_actions(out, bundle, p)
    low = (out["risk_level"] == "Low").values
    out["best_action"] = np.where(low, "Ship normally", ba)
    out["risk_after"] = np.where(low, p, after).round(4)
    out["suggested_action"] = out.apply(suggest, axis=1)
    return out


if __name__ == "__main__":
    b = load_bundle()
    res = score_orders(pd.read_csv(os.path.join(ROOT, "data", "sample_orders.csv")), b)
    print(res["risk_level"].value_counts().to_string())
    print(res[res.risk_level == "High"][["order_id", "rto_probability", "reasons", "best_action"]].head(5).to_string(index=False))
