"""Module 2: cleaning + feature engineering."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DEFAULTS = {"payment_mode": "COD", "order_value": 1000.0, "discount_pct": 0.0, "pincode": "000000",
            "city_tier": "Tier 2", "product_category": "Other", "courier_partner": "Unknown",
            "previous_orders": 0, "previous_rto_count": 0, "delivery_attempts": 1,
            "address_quality_score": 0.7, "order_hour": 12}
NUM_RAW = ["order_value", "discount_pct", "previous_orders", "previous_rto_count",
           "delivery_attempts", "address_quality_score", "order_hour"]
NUM = NUM_RAW + ["is_cod", "high_value", "pincode_rto_rate"]
CAT = ["city_tier", "product_category", "courier_partner"]
REQUIRED_NOTE = "Columns used: " + ", ".join(DEFAULTS)


def clean(df):
    df = df.copy()
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    if "order_id" not in df:
        df["order_id"] = [f"ORD{i}" for i in range(len(df))]
    for c, d in DEFAULTS.items():
        if c not in df:
            df[c] = d
    for c in NUM_RAW:
        df[c] = pd.to_numeric(df[c], errors="coerce")
        df[c] = df[c].fillna(df[c].median() if df[c].notna().any() else DEFAULTS[c])
    df["address_quality_score"] = df["address_quality_score"].clip(0, 1)
    pm = df["payment_mode"].astype(str).str.strip().str.upper()
    df["payment_mode"] = np.where(pm.isin(["COD", "CASH ON DELIVERY", "C"]), "COD", "Prepaid")
    df["pincode"] = df["pincode"].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    t = df["city_tier"].astype(str).str.extract(r"(\d)")[0]
    df["city_tier"] = ("Tier " + t).fillna("Tier 2")
    for c in ["product_category", "courier_partner"]:
        df[c] = df[c].fillna(DEFAULTS[c]).astype(str)
    df["customer_phone"] = (df["customer_phone"].fillna("").astype(str).str.replace(r"\.0$", "", regex=True)
                            if "customer_phone" in df else "")
    if "is_rto" in df:
        df["is_rto"] = pd.to_numeric(df["is_rto"], errors="coerce")
    return df


def fit_pincode_map(df, smoothing=10):
    g = df["is_rto"].mean()
    s = df.groupby("pincode")["is_rto"].agg(["sum", "count"])
    return ((s["sum"] + smoothing * g) / (s["count"] + smoothing)).to_dict(), float(g)


def add_features(df, pin_map, global_rate):
    df = df.copy()
    df["is_cod"] = (df["payment_mode"] == "COD").astype(int)
    df["high_value"] = (df["order_value"] > 3000).astype(int)
    df["pincode_rto_rate"] = df["pincode"].map(pin_map).fillna(global_rate)
    return df


def build_pipeline(model):
    pre = ColumnTransformer([("num", StandardScaler(), NUM),
                             ("cat", OneHotEncoder(handle_unknown="ignore"), CAT)])
    return Pipeline([("pre", pre), ("model", model)])
