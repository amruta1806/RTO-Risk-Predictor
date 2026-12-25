"""Module 5: analytics on scored orders.  Run: python src/analytics.py"""
import os, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def summary(s):
    has = "is_rto" in s and s["is_rto"].notna().any()
    return {"total_orders": len(s),
            "actual_rto_pct": float(s["is_rto"].mean() * 100) if has else None,
            "predicted_rto_pct": float(s["rto_probability"].mean() * 100),
            "high_risk": int((s.risk_level == "High").sum()),
            "medium_risk": int((s.risk_level == "Medium").sum()),
            "low_risk": int((s.risk_level == "Low").sum()),
            "value_at_risk": float(s.loc[s.risk_level == "High", "order_value"].sum())}


def pincode_table(s):
    g = s.groupby("pincode").agg(city=("city", "first") if "city" in s else ("pincode", "first"),
                                 orders=("pincode", "size"),
                                 avg_risk_pct=("rto_probability", lambda x: round(x.mean() * 100, 1)),
                                 high_risk_orders=("risk_level", lambda x: int((x == "High").sum())))
    if "is_rto" in s and s["is_rto"].notna().any():
        g["actual_rto_pct"] = (s.groupby("pincode")["is_rto"].mean() * 100).round(1)
    g["pincode_risk"] = pd.cut(g["avg_risk_pct"], [-1, 25, 50, 101], labels=["Low", "Medium", "High"])
    return g.reset_index().sort_values("avg_risk_pct", ascending=False)


def breakdown(s, col):
    g = s.groupby(col).agg(orders=("rto_probability", "size"),
                           avg_risk_pct=("rto_probability", lambda x: round(x.mean() * 100, 1)))
    if "is_rto" in s and s["is_rto"].notna().any():
        g["actual_rto_pct"] = (s.groupby(col)["is_rto"].mean() * 100).round(1)
    return g.reset_index()


if __name__ == "__main__":
    from predict import load_bundle, score_orders
    s = score_orders(pd.read_csv(os.path.join(ROOT, "data", "sample_orders.csv")), load_bundle())
    print(summary(s)); print(pincode_table(s).head(5).to_string(index=False))


def money(s, cost):
    has = "is_rto" in s and s["is_rto"].notna().any()
    n_rto = float(s["is_rto"].sum()) if has else float(s["rto_probability"].sum())
    act = s[s.risk_level.isin(["High", "Medium"])]
    return {"loss": n_rto * cost, "saved": float((act.rto_probability - act.risk_after).sum()) * cost,
            "act_orders": int(len(act))}


def monthly_trend(s):
    if "order_date" not in s:
        return None
    d = pd.to_datetime(s["order_date"], errors="coerce")
    if d.notna().sum() == 0:
        return None
    t = s.assign(month=d.dt.to_period("M").astype(str)).dropna(subset=["order_date"])
    g = t.groupby("month").agg(orders=("rto_probability", "size"),
                               predicted_rto_pct=("rto_probability", lambda x: round(x.mean() * 100, 1)))
    if "is_rto" in t and t["is_rto"].notna().any():
        g["actual_rto_pct"] = (t.groupby("month")["is_rto"].mean() * 100).round(1)
    return g.reset_index()


def courier_reco(s, bundle, min_orders=5):
    from explain import DEFAULT_COURIERS, proba
    couriers = sorted(set(s["courier_partner"].unique()) | set(DEFAULT_COURIERS))
    M = pd.DataFrame({c: proba(s.assign(courier_partner=c), bundle) for c in couriers})
    M["pincode"] = s["pincode"].values
    g = M.groupby("pincode").mean()
    res = pd.DataFrame({"orders": s.groupby("pincode").size(),
                        "current_risk_pct": (s.groupby("pincode")["rto_probability"].mean() * 100).round(1),
                        "best_courier": g.idxmin(axis=1),
                        "risk_with_best_pct": (g.min(axis=1) * 100).round(1)})
    res["improvement_pts"] = (res["current_risk_pct"] - res["risk_with_best_pct"]).round(1)
    return res[res.orders >= min_orders].reset_index().sort_values("improvement_pts", ascending=False)


def before_after(s, cost):
    """Expected RTO before vs after applying the best action to every High/Medium order."""
    p = s["rto_probability"].values
    act = s["risk_level"].isin(["High", "Medium"]).values
    after = (s["risk_after"].values * act) + (p * ~act)
    n = max(len(s), 1)
    return {"before_pct": p.sum() / n * 100, "after_pct": after.sum() / n * 100,
            "rto_avoided": float(p.sum() - after.sum()), "saved": float(p.sum() - after.sum()) * cost}
