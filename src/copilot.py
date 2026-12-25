"""Seller Copilot: answers order questions using local analytics."""
from collections import Counter

import pandas as pd

HELP = ("Try asking:\n- Which pincodes should I avoid?\n- Which courier is safest?\n- COD vs prepaid risk?\n"
        "- Which orders should I review?\n- Why is ORD123 risky?\n- Which product category is riskiest?\n"
        "- Why are my orders risky?\n- How much money am I losing?\n- Which city tier is riskiest?\n"
        "- How many high-risk orders do I have?")


def _reasons(s):
    c = Counter()
    for t in s[s.risk_level == "High"].reasons:
        for part in str(t).split("; "):
            if " (+" in part:
                c[part.split(" (+")[0]] += 1
    return c


def _pincodes(s, n=5):
    g = s.groupby("pincode").rto_probability.agg(["mean", "size"])
    return g[g["size"] >= 5].sort_values("mean", ascending=False).head(n)


def build_context(s, cost):
    hi = int((s.risk_level == "High").sum())
    lines = [f"Orders: {len(s)}; high-risk: {hi}; medium: {int((s.risk_level == 'Medium').sum())}; "
             f"average predicted RTO: {s.rto_probability.mean():.1%}; cost per RTO: Rs {cost}"]
    if "is_rto" in s and s["is_rto"].notna().any():
        lines.append(f"Actual RTO rate: {s['is_rto'].mean():.1%}")
    for col in ["payment_mode", "city_tier", "courier_partner", "product_category"]:
        g = s.groupby(col).rto_probability.mean().sort_values(ascending=False)
        lines.append(f"Avg risk by {col}: " + ", ".join(f"{k}={v:.0%}" for k, v in g.items()))
    pc = _pincodes(s, 8)
    lines.append("Riskiest pincodes: " + ", ".join(f"{i}={r['mean']:.0%} ({int(r['size'])} orders)" for i, r in pc.iterrows()))
    lines.append("Top risk drivers in high-risk orders: " + ", ".join(f"{k} ({v})" for k, v in _reasons(s).most_common(6)))
    lines.append(f"High-risk order value: Rs {s.loc[s.risk_level == 'High', 'order_value'].sum():,.0f}")
    return "\n".join(lines)


def _order_answer(q, s):
    ids = s["order_id"].astype(str)
    matches = [order_id for order_id in ids if order_id.lower() in q.lower()]
    if not matches:
        return None
    row = s.loc[ids == matches[0]].iloc[0]
    return (f"**Order {row['order_id']}** is **{row['risk_level']} risk** "
            f"({row['rto_probability']:.0%} estimated RTO risk). "
            f"Payment: {row['payment_mode']}; value: ₹{row['order_value']:,.0f}; "
            f"pincode: {row['pincode']}. "
            f"Risk drivers: {row['reasons']}. "
            f"Suggested action: **{row['best_action']}** "
            f"(model-estimated risk after action: {row['risk_after']:.0%}).")


def answer_rules(q, s, cost):
    q = q.lower()
    order_answer = _order_answer(q, s)
    if order_answer:
        return order_answer
    if any(w in q for w in ["pincode", "pin code", "area", "avoid", "postal code"]):
        pc = _pincodes(s)
        if not len(pc):
            return "Not enough orders per pincode yet (need 5+)."
        return ("**Pincodes with the highest estimated risk** "
                "(5+ orders each; investigate rather than block customers by area):\n" + "\n".join(
            f"- {i}: {r['mean']:.0%} average risk ({int(r['size'])} orders)" for i, r in pc.iterrows()) + \
            "\n\nConsider targeted address confirmation or a prepaid option for individual high-risk COD orders.")
    if "courier" in q or "delivery partner" in q:
        g = s.groupby("courier_partner").rto_probability.mean().sort_values()
        return (f"**Safest courier:** {g.index[0]} ({g.iloc[0]:.0%} avg risk). **Riskiest:** {g.index[-1]} "
                f"({g.iloc[-1]:.0%}). See the Pincode & Courier tab for a pincode-wise recommendation.")
    if any(w in q for w in ["cod", "prepaid", "payment"]):
        g = s.groupby("payment_mode").rto_probability.mean()
        if {"COD", "Prepaid"} <= set(g.index):
            prepaid_risk = float(g["Prepaid"])
            ratio = f"{g['COD'] / prepaid_risk:.1f}x higher" if prepaid_risk > 0 else "higher"
            return (f"COD orders average **{g['COD']:.0%}** risk vs **{g['Prepaid']:.0%}** for prepaid "
                    f"({ratio}). Consider offering prepaid to individual high-risk COD orders.")
        return "Only one payment mode in this data."
    if any(w in q for w in ["product", "category", "products"]):
        g = s.groupby("product_category").rto_probability.agg(["mean", "size"]).sort_values("mean", ascending=False)
        return "**Estimated risk by product category:**\n" + "\n".join(
            f"- {i}: {r['mean']:.0%} average risk ({int(r['size'])} orders)" for i, r in g.head(8).iterrows())
    if any(w in q for w in ["trend", "monthly", "month", "increasing", "over time"]):
        if "order_date" not in s:
            return "There is no order date column to calculate a trend."
        dates = pd.to_datetime(s["order_date"], errors="coerce")
        dated = s.loc[dates.notna()].copy()
        if dated.empty:
            return "I couldn't find valid order dates to calculate a trend."
        dated["month"] = dates[dates.notna()].dt.to_period("M").astype(str).values
        grouped = dated.groupby("month").agg(
            orders=("rto_probability", "size"),
            predicted=("rto_probability", "mean"))
        lines = [f"- {month}: {row.orders} orders, {row.predicted:.0%} predicted RTO"
                 for month, row in grouped.iterrows()]
        return "**Monthly predicted RTO trend:**\n" + "\n".join(lines)
    if any(w in q for w in ["which orders", "orders should", "review", "dispatch", "top orders"]):
        high = s[s.risk_level == "High"].sort_values("rto_probability", ascending=False).head(5)
        if high.empty:
            return "There are no High-risk orders in the current data."
        return "**Highest-risk orders to review** (model estimates):\n" + "\n".join(
            f"- {r.order_id}: {r.rto_probability:.0%} risk; {r.payment_mode}; "
            f"{r.best_action}" for r in high.itertuples())
    if any(w in q for w in ["tier", "city", "cities"]):
        g = s.groupby("city_tier").rto_probability.mean().sort_values(ascending=False)
        return "**Risk by city tier:** " + ", ".join(f"{k}: {v:.0%}" for k, v in g.items())
    if any(w in q for w in ["why", "reason", "driver", "cause"]):
        c = _reasons(s).most_common(5)
        if not c:
            return "No high-risk orders to explain."
        return "**Top reasons behind high-risk orders:**\n" + "\n".join(f"- {k}: {v} orders" for k, v in c)
    if any(w in q for w in ["money", "loss", "lose", "save", "saving", "cost", "rupee"]):
        n = s["is_rto"].sum() if "is_rto" in s and s["is_rto"].notna().any() else s.rto_probability.sum()
        act = s[s.risk_level.isin(["High", "Medium"])]
        sv = (act.rto_probability - act.risk_after).sum() * cost
        return (f"Estimated RTO loss: **Rs {n * cost:,.0f}** (at Rs {cost} per RTO). Applying the best action to "
                f"{len(act)} risky orders has a model-estimated potential saving of **Rs {sv:,.0f}**. "
                "This is a simulation, not measured savings.")
    if any(w in q for w in ["how many", "high risk", "high-risk", "risky"]):
        vc = s.risk_level.value_counts()
        return (f"High: **{vc.get('High', 0)}**, Medium: **{vc.get('Medium', 0)}**, Low: **{vc.get('Low', 0)}** "
                f"out of {len(s)} orders. High-risk order value: Rs {s.loc[s.risk_level == 'High', 'order_value'].sum():,.0f}.")
    vc = s.risk_level.value_counts()
    return (f"**Order snapshot:** {len(s)} orders; {vc.get('High', 0)} High, {vc.get('Medium', 0)} Medium, "
            f"{vc.get('Low', 0)} Low; average predicted RTO risk is {s.rto_probability.mean():.1%}.\n\n"
            "Ask a specific question for more detail.\n\n" + HELP)


