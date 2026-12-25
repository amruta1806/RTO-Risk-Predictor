"""One-click reports: Excel workbook and PDF summary."""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

from analytics import before_after, money, pincode_table, summary


def _kpis(s, cost):
    sm, ba, mn = summary(s), before_after(s, cost), money(s, cost)
    rows = [("Total orders", f"{sm['total_orders']:,}"),
            ("Actual RTO %", f"{sm['actual_rto_pct']:.1f}" if sm["actual_rto_pct"] is not None else "n/a"),
            ("Predicted RTO %", f"{sm['predicted_rto_pct']:.1f}"), ("High-risk orders", sm["high_risk"]),
            ("Medium-risk orders", sm["medium_risk"]), ("Value of high-risk orders (Rs)", f"{sm['value_at_risk']:,.0f}"),
            ("Cost per RTO (Rs)", cost), ("Estimated RTO loss (Rs)", f"{mn['loss']:,.0f}"),
            ("Expected RTO % before actions", f"{ba['before_pct']:.1f}"),
            ("Expected RTO % after best actions", f"{ba['after_pct']:.1f}"),
            ("RTO orders avoided", f"{ba['rto_avoided']:.0f}"), ("Estimated saving (Rs)", f"{ba['saved']:,.0f}")]
    return rows


def build_excel(s, cost):
    buf = io.BytesIO()
    cols = ["order_id", "payment_mode", "order_value", "pincode", "rto_probability", "risk_level", "reasons", "best_action",
            "risk_after", "suggested_action"]
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(_kpis(s, cost), columns=["Metric", "Value"]).to_excel(w, sheet_name="Summary", index=False)
        s[s.risk_level == "High"].sort_values("rto_probability", ascending=False)[cols].to_excel(w, sheet_name="High-risk orders", index=False)
        pincode_table(s).to_excel(w, sheet_name="Pincode risk", index=False)
        for ws in w.book.worksheets:
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(45, max(12, max(len(str(c.value or "")) for c in col[:50]) + 2))
    return buf.getvalue()


def build_pdf(s, cost):
    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69)); fig.patch.set_facecolor("white")
        fig.text(0.08, 0.94, "RTO Risk Report", fontsize=24, weight="bold", color="#312e81")
        fig.text(0.08, 0.91, "Before / after summary for the seller", fontsize=11, color="#6b7280")
        y = 0.85
        for k, v in _kpis(s, cost):
            fig.text(0.08, y, k, fontsize=12); fig.text(0.62, y, str(v), fontsize=12, weight="bold"); y -= 0.042
        pdf.savefig(fig); plt.close(fig)
        fig, ax = plt.subplots(2, 2, figsize=(8.27, 11.69)); fig.suptitle("Risk overview", fontsize=16, weight="bold")
        order = ["Low", "Medium", "High"]; cl = ["#22c55e", "#f59e0b", "#ef4444"]
        ax[0, 0].bar(order, s.risk_level.value_counts().reindex(order).fillna(0), color=cl); ax[0, 0].set_title("Orders by risk level")
        for a, col, ttl in [(ax[0, 1], "payment_mode", "Avg risk % by payment"), (ax[1, 0], "city_tier", "Avg risk % by city tier"),
                            (ax[1, 1], "courier_partner", "Avg risk % by courier")]:
            g = s.groupby(col).rto_probability.mean() * 100
            a.bar(g.index.astype(str), g.values, color="#6366f1"); a.set_title(ttl); a.tick_params(axis="x", rotation=30)
        fig.tight_layout(rect=[0, 0, 1, 0.96]); pdf.savefig(fig); plt.close(fig)
        fig, ax = plt.subplots(figsize=(8.27, 11.69)); ax.axis("off")
        ax.set_title("Riskiest pincodes (5+ orders)", fontsize=16, weight="bold")
        pt = pincode_table(s); pt = pt[pt.orders >= 5].head(20)[["pincode", "city", "orders", "avg_risk_pct", "high_risk_orders"]]
        if len(pt):
            t = ax.table(cellText=pt.values, colLabels=list(pt.columns), loc="upper center", cellLoc="center")
            t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 1.5)
        pdf.savefig(fig); plt.close(fig)
    return buf.getvalue()
