"""Pilot assignment, outcome feedback, fairness summaries, and action audit helpers."""
import os
import time
import hashlib

import pandas as pd


PILOT_COLUMNS = ["order_id", "group", "assigned_at", "risk", "payment_mode", "order_value",
                 "pincode", "action", "action_applied", "actual_rto"]
AUDIT_COLUMNS = ["time", "order_id", "action", "risk", "result", "details"]


def load_benchmarks(source):
    """Load pincode benchmark CSV. rto_rate must be a fraction from 0 to 1."""
    df = source.copy() if isinstance(source, pd.DataFrame) else pd.read_csv(source, dtype={"pincode": str})
    df.columns = [str(c).strip().lower() for c in df.columns]
    required = {"pincode", "rto_rate"}
    if not required.issubset(df.columns):
        raise ValueError("Benchmark CSV needs pincode and rto_rate columns (rto_rate as 0-1).")
    df["pincode"] = df["pincode"].astype(str).str.replace(r"\.0$", "", regex=True)
    df["pincode"] = df["pincode"].str.replace(r"\D", "", regex=True)
    df["rto_rate"] = pd.to_numeric(df["rto_rate"], errors="coerce")
    if df["rto_rate"].isna().any() or not df["rto_rate"].between(0, 1).all():
        raise ValueError("Every rto_rate must be a number from 0 to 1, e.g. 0.24 for 24%.")
    if (df["pincode"].str.len() != 6).any():
        raise ValueError("Pincodes must contain six digits.")
    return df.groupby("pincode")["rto_rate"].mean().to_dict()


def fairness_summary(scored, group_col, min_orders=5):
    """Compare risk/action rates across available proxy groups, not protected-class fairness."""
    if group_col not in scored:
        return pd.DataFrame()
    d = scored.copy()
    d[group_col] = d[group_col].fillna("Unknown").astype(str)
    d["high_risk_pct"] = (d["risk_level"] == "High").astype(float) * 100
    result = d.groupby(group_col).agg(
        orders=("order_id", "size"),
        avg_predicted_risk_pct=("rto_probability", lambda x: round(x.mean() * 100, 1)),
        high_risk_order_pct=("high_risk_pct", "mean"),
    )
    result["high_risk_order_pct"] = result["high_risk_order_pct"].round(1)
    return result[result.orders >= min_orders].reset_index().sort_values(
        "avg_predicted_risk_pct", ascending=False)


def append_pilot_orders(scored, path, seed_material):
    """Randomly assign previously unseen orders to persistent control/intervention groups."""
    if os.path.exists(path):
        pilot = pd.read_csv(path, dtype={"order_id": str})
    else:
        pilot = pd.DataFrame(columns=PILOT_COLUMNS)
    if "order_id" not in pilot:
        pilot = pd.DataFrame(columns=PILOT_COLUMNS)
    seen = set(pilot["order_id"].astype(str))
    additions = []
    for row in scored.itertuples():
        order_id = str(row.order_id)
        if order_id in seen:
            continue
        digest = hashlib.sha256(f"{seed_material}:{order_id}".encode()).digest()
        group = "Intervention" if digest[0] % 2 else "Control"
        additions.append({
            "order_id": order_id, "group": group,
            "assigned_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "risk": float(row.rto_probability), "payment_mode": row.payment_mode,
            "order_value": float(row.order_value), "pincode": str(row.pincode),
            "action": row.best_action, "action_applied": "",
            "actual_rto": "",
        })
    if additions:
        pilot = pd.concat([pilot, pd.DataFrame(additions)], ignore_index=True)
    pilot = pilot.reindex(columns=PILOT_COLUMNS)
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    pilot.to_csv(path, index=False)
    return pilot, len(additions)


def update_pilot_outcomes(pilot, outcomes):
    """Merge a seller feedback CSV with order_id,is_rto and optional action_applied."""
    data = outcomes.copy()
    data.columns = [str(c).strip().lower() for c in data.columns]
    if not {"order_id", "is_rto"}.issubset(data.columns):
        raise ValueError("Feedback CSV needs order_id and is_rto columns.")
    data["order_id"] = data["order_id"].astype(str).str.strip()
    if data["order_id"].eq("").any():
        raise ValueError("Feedback order_id values cannot be blank.")
    data["is_rto"] = pd.to_numeric(data["is_rto"], errors="coerce")
    if data["is_rto"].isna().any() or not data["is_rto"].isin([0, 1]).all():
        raise ValueError("is_rto values must be 1 for returned/RTO or 0 for delivered.")
    if "action_applied" in data.columns:
        values = data["action_applied"].astype(str).str.lower().str.strip()
        mapped = values.map({"true": 1, "1": 1, "yes": 1, "applied": 1,
                             "false": 0, "0": 0, "no": 0, "not applied": 0})
        if mapped.isna().any():
            raise ValueError("action_applied values must be yes/no, true/false, or 1/0.")
        data["action_applied"] = mapped
    if data["order_id"].duplicated().any():
        raise ValueError("Feedback CSV must have at most one row per order_id.")
    updated = pilot.copy()
    updated["order_id"] = updated["order_id"].astype(str)
    for column in ("actual_rto", "action_applied"):
        if column not in updated:
            updated[column] = None
        updated[column] = updated[column].astype(object)
    idx = updated.set_index("order_id")
    unknown_ids = sorted(set(data["order_id"]) - set(idx.index))
    if unknown_ids:
        raise ValueError(
            f"Feedback contains {len(unknown_ids)} order_id value(s) not found in pilot assignments."
        )
    for r in data.itertuples(index=False):
        if r.order_id not in idx.index:
            continue
        idx.loc[r.order_id, "actual_rto"] = int(r.is_rto)
        if "action_applied" in data.columns and not pd.isna(r.action_applied):
            idx.loc[r.order_id, "action_applied"] = int(r.action_applied)
    return idx.reset_index()


def pilot_metrics(pilot):
    if pilot.empty or "actual_rto" not in pilot:
        return {}
    d = pilot.copy()
    d["actual_rto"] = pd.to_numeric(d["actual_rto"], errors="coerce")
    done = d[d["actual_rto"].isin([0, 1])]
    result = {}
    for group in ["Control", "Intervention"]:
        g = done[done.group == group]
        result[group.lower()] = {
            "orders": int(len(g)),
            "rto_rate": float(g.actual_rto.mean()) if len(g) else None,
        }
        if group == "Intervention" and "action_applied" in g:
            applied = pd.to_numeric(g["action_applied"], errors="coerce")
            result[group.lower()]["action_applied_rate"] = (
                float(applied.dropna().mean()) if applied.notna().any() else None)
    if result["control"]["rto_rate"] is not None and result["intervention"]["rto_rate"] is not None:
        c = result["control"]["rto_rate"]
        i = result["intervention"]["rto_rate"]
        result["relative_rto_change_pct"] = ((i - c) / c * 100) if c else None
    else:
        result["relative_rto_change_pct"] = None
    return result


def drift_summary(pilot, min_orders=30):
    """Calibration-gap monitor from labeled pilot feedback; not a full drift detector."""
    if pilot.empty:
        return {"status": "No labeled outcomes yet"}
    d = pilot.copy()
    d["actual_rto"] = pd.to_numeric(d["actual_rto"], errors="coerce")
    d["risk"] = pd.to_numeric(d["risk"], errors="coerce")
    d = d.dropna(subset=["actual_rto", "risk"])
    if len(d) < min_orders:
        return {"status": f"Need {min_orders - len(d)} more labeled outcomes", "orders": len(d)}
    actual = float(d.actual_rto.mean())
    predicted = float(d.risk.mean())
    gap = actual - predicted
    status = "Review calibration" if abs(gap) >= 0.10 else "No large calibration gap detected"
    return {"status": status, "orders": len(d), "actual_rate": actual,
            "predicted_rate": predicted, "gap": gap}


def append_audit(path, order_id, action, risk, result, details=""):
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.exists(path)
    row = pd.DataFrame([{
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "order_id": str(order_id), "action": str(action),
        "risk": "" if risk is None else float(risk),
        "result": str(result), "details": str(details),
    }], columns=AUDIT_COLUMNS)
    row.to_csv(path, mode="a", header=new, index=False)
