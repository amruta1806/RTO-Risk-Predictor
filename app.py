"""Module 6: Streamlit dashboard.  Run: python -m streamlit run app.py"""
import html, json, os, sys, time
import altair as alt
import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "src"))
from analytics import before_after, breakdown, courier_reco, money, monthly_trend, pincode_table, summary
from explain import whatif
from auth import create_user, ensure_demo, login as do_login, seller_dir
from copilot import answer_rules
from fraud import detect as detect_fraud
from gatekeeper import decide, load_policy, response_for, save_policy
from importers import import_orders
from messaging import read_log, send_and_log
from notify import LANGS, customer_message
from optimizer import optimize
from reports import build_excel, build_pdf
from operations import (append_audit, append_pilot_orders, drift_summary, fairness_summary,
                        load_benchmarks, pilot_metrics, update_pilot_outcomes)
from predict import MODEL_PATH, load_bundle, score_orders

st.set_page_config(page_title="RTO Risk Predictor", page_icon="📦", layout="wide")

CSS = """
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stStatusWidget"],
[data-testid="stAppDeployButton"],[data-testid="stMainMenu"],[data-testid="stDecoration"],
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],#MainMenu,footer{display:none !important}
.stApp,[data-testid="stAppViewContainer"]{
    background:
        radial-gradient(ellipse at 12% 0%,rgba(37,99,235,.16),transparent 34%),
        linear-gradient(145deg,#0b1220 0%,#0d1728 55%,#0b1220 100%);
    color:#e5e7eb
}
.block-container{padding:1.8rem 2rem 3rem;max-width:1440px}
.brand{display:flex;align-items:center;gap:13px}
.brand-mark{
    display:grid;place-items:center;width:42px;height:42px;border-radius:12px;
    background:linear-gradient(145deg,#3b82f6,#2563eb);color:#fff;font-weight:800;
    font-size:1.15rem;box-shadow:0 8px 22px rgba(37,99,235,.28)
}
.title{font-size:1.55rem;font-weight:750;letter-spacing:-.025em;color:#f8fafc}
.subtitle{font-size:.88rem;color:#94a3b8;margin-top:2px}
.kpi,.card,.ins{
    background:linear-gradient(145deg,rgba(17,28,46,.96),rgba(15,23,42,.96));
    border:1px solid #26364f;border-radius:14px;padding:16px 18px;
    box-shadow:0 8px 24px rgba(2,6,23,.16)
}
.kpi{min-height:112px;position:relative;overflow:hidden}
.kpi:before{content:"";position:absolute;inset:0 auto 0 0;width:3px;background:var(--c,#3b82f6)}
.kpi .l{font-size:.75rem;color:#94a3b8;font-weight:650;letter-spacing:.035em;text-transform:uppercase}
.kpi .v{font-size:1.72rem;font-weight:750;color:#f8fafc;line-height:1.4;letter-spacing:-.025em}
.kpi .s{font-size:.78rem;color:#94a3b8}
.ins{height:100%;min-height:88px}
.ins .t{font-weight:650;color:#e2e8f0}.ins .d{color:#94a3b8;font-size:.82rem;margin-top:5px}
.card{color:#e2e8f0}
.badge{display:inline-block;padding:3px 12px;border-radius:999px;color:#fff;font-weight:650;font-size:.82rem}
.gauge{height:10px;border-radius:999px;background:#26364f;overflow:hidden;margin:8px 0 12px}
.gauge>div{height:100%;border-radius:999px}
.sec{margin:30px 0 12px;padding-bottom:9px;border-bottom:1px solid #22314a}
.sec .tt{font-size:1.12rem;font-weight:700;color:#f1f5f9;letter-spacing:-.01em}
.sec .ss{font-size:.82rem;color:#94a3b8;margin-top:3px}
div[data-baseweb="tab-list"]{flex-wrap:wrap;gap:5px;border-bottom:1px solid #26364f}
button[data-baseweb="tab"]{color:#94a3b8;font-weight:600}
button[data-baseweb="tab"][aria-selected="true"]{color:#93c5fd}
div[data-baseweb="tab-highlight"]{background-color:#3b82f6}
.stButton>button,.stDownloadButton>button,[data-testid="stPopover"]>button{
    background:#14223a;color:#e2e8f0;border:1px solid #30435f;border-radius:9px;
    font-weight:600;transition:all .15s ease
}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stPopover"]>button:hover{
    background:#1b3152;color:#fff;border-color:#4b6b98
}
.stButton>button[kind="primary"]{background:#2563eb;border-color:#3b82f6;color:#fff}
.stButton>button[kind="primary"]:hover{background:#1d4ed8;border-color:#60a5fa}
input,textarea,[data-baseweb="input"]>div,[data-baseweb="textarea"]>div,
[data-baseweb="select"]>div{
    background-color:#0e192b!important;color:#e2e8f0!important;border-color:#30415c!important;
    border-radius:8px!important
}
input::placeholder,textarea::placeholder{color:#718096!important}
label,[data-testid="stWidgetLabel"] p{color:#cbd5e1!important}
[data-testid="stForm"],[data-testid="stExpander"]{
    border-color:#26364f!important;border-radius:12px!important
}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid #26364f;border-radius:10px;overflow:hidden}
[data-testid="stAlert"]{border-radius:10px}
.stCaption,[data-testid="stCaptionContainer"]{color:#94a3b8}
div[data-testid="stMetric"]{background:#111c2e;border:1px solid #26364f;border-radius:12px;padding:12px 14px}
div[data-testid="stMetric"] label{color:#94a3b8!important}
div[data-testid="stMetric"] [data-testid="stMetricValue"]{color:#f8fafc}
div[data-testid="stImage"] img{border-radius:10px;border:1px solid #26364f}
@media(max-width:768px){
    .block-container{padding:1rem 1rem 2rem}
    .title{font-size:1.3rem}
    .kpi{min-height:96px;padding:13px}
    .kpi .v{font-size:1.4rem}
}
"""
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

RISK_COLORS = {"Low": "#22c55e", "Medium": "#f59e0b", "High": "#ef4444"}
ROW_CSS = {"High": "background-color:#fee2e2;color:#991b1b",
           "Medium": "background-color:#fef3c7;color:#92400e",
           "Low": "background-color:#dcfce7;color:#166534"}


def kpi_html(label, value, sub="", color="#4f46e5"):
    return (f'<div class="kpi" style="--c:{color}"><div class="l">{label}</div>'
            f'<div class="v">{value}</div><div class="s">{sub}</div></div>')


def kpi(col, label, value, sub="", color="#4f46e5"):
    col.markdown(kpi_html(label, value, sub, color), unsafe_allow_html=True)


def section(title, sub=""):
    st.markdown(f'<div class="sec"><div><div class="tt">{title}</div>'
                f'<div class="ss">{sub}</div></div></div>', unsafe_allow_html=True)


def insights(df):
    out = []
    pm = df.groupby("payment_mode").rto_probability.mean()
    if {"COD", "Prepaid"} <= set(pm.index) and pm["Prepaid"] > 0:
        out.append(("💳", f"COD is {pm['COD'] / pm['Prepaid']:.1f}x riskier than prepaid",
                    f"{pm['COD']:.0%} vs {pm['Prepaid']:.0%} average risk"))
    t = df.groupby("city_tier").rto_probability.mean().sort_values(ascending=False)
    out.append(("🏙️", f"{t.index[0]} cities are the riskiest", f"{t.iloc[0]:.0%} average risk"))
    pc = df.groupby("pincode").rto_probability.agg(["mean", "size"])
    pc = pc[pc["size"] >= 5]
    if len(pc):
        out.append(("📍", f"Pincode {pc['mean'].idxmax()} needs attention", f"{pc['mean'].max():.0%} average risk"))
    c = df.groupby("courier_partner").rto_probability.mean()
    out.append(("🚚", f"{c.idxmin()} is the safest courier", f"{c.min():.0%} average risk"))
    return out


def style_risk(df):
    sty = df.style
    return (getattr(sty, "map", None) or sty.applymap)(lambda v: ROW_CSS.get(v, ""), subset=["risk_level"])


def queue_for_review(sdir, row):
    os.makedirs(sdir, exist_ok=True)
    path = os.path.join(sdir, "review_queue.csv")
    queue = pd.read_csv(path, dtype={"order_id": str}) if os.path.exists(path) else pd.DataFrame()
    order_id = str(row["order_id"])
    if "order_id" in queue and order_id in queue["order_id"].astype(str).values:
        return False
    item = pd.DataFrame([{
        "order_id": order_id,
        "queued_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "risk": float(row["rto_probability"]),
        "payment_mode": row["payment_mode"],
        "order_value": row["order_value"],
        "pincode": row["pincode"],
        "suggested_action": row["suggested_action"],
    }])
    pd.concat([queue, item], ignore_index=True).to_csv(path, index=False)
    return True


def audit_action(sdir, row, action, result, details=""):
    append_audit(os.path.join(sdir, "action_audit.csv"), row["order_id"], action,
                 row["rto_probability"], result, details)


def handle_high_risk(cfg, row, lang, sdir):
    if cfg["high_risk_action"] == "Manual review queue":
        added = queue_for_review(sdir, row)
        result = "Queued for review" if added else "Already in review queue"
        audit_action(sdir, row, "Manual review", result, row["suggested_action"])
        return True, result
    ok, info = send_and_log(cfg, row, lang, sdir)
    audit_action(sdir, row, "WhatsApp confirmation", "Sent" if ok else "Failed", info)
    return ok, info


def chart(c):
    themed = (c.configure(background="transparent").configure_view(stroke=None)
              .configure_axis(labelColor="#cbd5e1", titleColor="#94a3b8",
                              gridColor="#26364f", domainColor="#40516b", tickColor="#40516b")
              .configure_legend(labelColor="#cbd5e1", titleColor="#94a3b8")
              .configure_title(color="#e2e8f0"))
    st.altair_chart(themed, width="stretch")


def donut(df):
    d = df.risk_level.value_counts().reindex(["Low", "Medium", "High"]).fillna(0).reset_index()
    d.columns = ["risk", "orders"]
    return alt.Chart(d).mark_arc(innerRadius=65).encode(
        theta="orders:Q", tooltip=["risk", "orders"],
        color=alt.Color("risk:N", scale=alt.Scale(domain=list(RISK_COLORS), range=list(RISK_COLORS.values())),
                        legend=alt.Legend(orient="bottom", title=None))).properties(height=290)


def risk_bar(df, col, title):
    d = breakdown(df, col)
    return alt.Chart(d).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#2563eb").encode(
        x=alt.X(f"{col}:N", sort="-y", title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("avg_risk_pct:Q", title="Avg risk %"), tooltip=[col, "orders", "avg_risk_pct"]
    ).properties(title=title, height=260)


@st.cache_resource
def get_bundle():
    if not os.path.exists(MODEL_PATH):
        from data_generator import generate
        from train_model import main as train
        os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
        sample = os.path.join(ROOT, "data", "sample_orders.csv")
        if not os.path.exists(sample):
            generate().to_csv(sample, index=False)
        train(sample)
    return load_bundle()


@st.cache_data(show_spinner="Scoring orders...")
def get_scored(raw_df, _bundle, model_stamp, benchmarks):
    return score_orders(raw_df, _bundle, benchmarks)


bundle = get_bundle()
stamp = os.path.getmtime(MODEL_PATH)
sample_csv = os.path.join(ROOT, "data", "sample_orders.csv")

ensure_demo()
if not st.session_state.get("user"):
    st.markdown("### RTO Risk Predictor\nSign in to your seller account")
    l1, l2 = st.tabs(["Login", "Create account"])
    with l1:
        with st.form("login"):
            em = st.text_input("Email")
            pw = st.text_input("Password", type="password")
            ok_login = st.form_submit_button("Login", type="primary")
        if ok_login:
            u = do_login(em, pw)
            if u:
                st.session_state["user"] = u; st.rerun()
            else:
                st.error("Wrong email or password.")
        if st.button("▶ Continue with demo account"):
            st.session_state["user"] = do_login("demo@rto.com", "demo123"); st.rerun()
        st.caption("Demo account: demo@rto.com / demo123")
    with l2:
        with st.form("signup"):
            nm = st.text_input("Your name / store name")
            em2 = st.text_input("Email ")
            pw2 = st.text_input("Password (min 6 characters)", type="password")
            ok_sign = st.form_submit_button("Create account", type="primary")
        if ok_sign:
            ok, msg = create_user(nm, em2, pw2)
            (st.success if ok else st.error)(msg)
    st.stop()
user = st.session_state["user"]
sdir = seller_dir(user["id"])

head, imp, sett = st.columns([6, 1.4, 1.4], vertical_alignment="center")
head.markdown('<div class="brand"><div class="brand-mark">R</div><div>'
              '<div class="title">RTO Risk Predictor</div>'
              '<div class="subtitle">Seller operations · Predict return risk before you ship</div>'
              '</div></div>', unsafe_allow_html=True)
with imp.popover("Import CSV", width="stretch"):
    up = st.file_uploader("Upload orders CSV", type="csv")
    fmt = st.selectbox("File format", ["Auto-detect", "Standard", "Shopify export", "WooCommerce export"])
    saved_csv = os.path.join(sdir, "orders.csv")
    use_sample = st.checkbox("Use sample data instead", value=False) if os.path.exists(saved_csv) else True
    st.caption("Needs payment_mode, order_value, pincode… Missing columns are auto-filled. "
               "Add is_rto (1/0) to see actual RTO %. Add customer_phone for WhatsApp.")
    if os.path.exists(sample_csv):
        st.download_button("⬇ Download sample CSV", open(sample_csv, "rb").read(), "sample_orders.csv", "text/csv")
    st.divider()
    benchmark_up = st.file_uploader("Optional pincode benchmark CSV", type="csv", key="benchmark_upload")
    st.caption("Use an external benchmark you are licensed to use. Required columns: pincode, rto_rate as 0-1 (for example 0.24 = 24%). This replaces the model's pincode baseline when scoring.")
    if benchmark_up is not None:
        try:
            benchmark_df = pd.read_csv(benchmark_up, dtype={"pincode": str})
            load_benchmarks(benchmark_df)
            benchmark_df.to_csv(os.path.join(sdir, "pincode_benchmarks.csv"), index=False)
            st.success("Pincode benchmarks saved for this seller.")
        except (ValueError, pd.errors.ParserError) as e:
            st.error(f"Could not use benchmark CSV: {e}")
with sett.popover("Settings", width="stretch"):
    st.markdown(f"Signed in as **{user['name']}**")
    st.markdown("**Business**")
    cost = st.number_input("Cost of one RTO (₹)", 50, 5000, 200, step=50,
                           help="Shipping both ways + packaging + handling")
    st.markdown("**WhatsApp**")
    high_risk_action = st.selectbox("Automatic action for High-risk orders",
                                ["WhatsApp confirmation / prepaid offer", "Manual review queue"])
    msg_lang = LANGS[st.selectbox("Customer message language", list(LANGS))]
    auto_single = st.checkbox("Run the selected action automatically for High-risk orders", value=False)
    st.caption("Automated phone calls require a telephony provider and are not enabled in this build.")
    with st.expander("Meta Cloud API settings"):
        cfg = {"dry_run": st.checkbox("Dry run (don't really send)", value=True),
               "token": st.text_input("Meta access token", type="password"),
               "phone_id": st.text_input("Phone number ID"),
               "mode": "template" if st.radio("Message type", ["Template (first contact)", "Text (within 24h)"])
               .startswith("Template") else "text",
               "template": st.text_input("Template name", "hello_world"),
               "lang": st.text_input("Template language", "en_US"),
               "nvars": st.number_input("Template variables (0-2)", 0, 2, 0)}
        st.caption("Dry run is ON by default so nothing is sent until you untick it.")
    cfg["high_risk_action"] = high_risk_action
    if st.button("Log out"):
        st.session_state.pop("user", None); st.rerun()
st.session_state.setdefault("sent", set())

if up is not None:
    try:
        raw = pd.read_csv(up)
        raw.to_csv(saved_csv, index=False)
    except Exception as e:
        st.error(f"Could not read CSV: {e}"); st.stop()
elif os.path.exists(saved_csv) and not use_sample:
    raw = pd.read_csv(saved_csv)
else:
    raw = pd.read_csv(sample_csv)
raw, platform = import_orders(raw, fmt)

benchmark_path = os.path.join(sdir, "pincode_benchmarks.csv")
benchmark_map = {}
if os.path.exists(benchmark_path):
    try:
        benchmark_map = load_benchmarks(benchmark_path)
    except (ValueError, pd.errors.ParserError) as e:
        st.error(f"Saved pincode benchmarks are invalid: {e}")
        st.stop()
benchmark_stamp = os.path.getmtime(benchmark_path) if os.path.exists(benchmark_path) else 0
scored = get_scored(raw, bundle, (stamp, benchmark_stamp), benchmark_map)
sm, mn = summary(scored), money(scored, cost)

t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12 = st.tabs([
    "Overview", "Scored Orders", "Pincode & Courier", "Model Evaluation", "Single Order",
    "Live Feed", "COD Gatekeeper", "WhatsApp Workflow", "Fraud Check", "Copilot", "Reports",
    "Pilot & Model Health"])

# ---------------------------------------------------------------- Overview
with t1:
    c = st.columns(5)
    kpi(c[0], "Total orders", f"{sm['total_orders']:,}", "in this file", "#4f46e5")
    kpi(c[1], "Actual RTO", f"{sm['actual_rto_pct']:.1f}%" if sm["actual_rto_pct"] is not None else "n/a",
        "from your data", "#0ea5e9")
    kpi(c[2], "Predicted RTO", f"{sm['predicted_rto_pct']:.1f}%", "model estimate", "#8b5cf6")
    kpi(c[3], "High-risk orders", f"{sm['high_risk']:,}", f"{sm['medium_risk']:,} medium risk", "#ef4444")
    kpi(c[4], "Value at risk", f"₹{sm['value_at_risk']:,.0f}", "value of high-risk orders", "#f59e0b")
    st.write("")
    m = st.columns(3)
    kpi(m[0], "Estimated RTO loss", f"₹{mn['loss']:,.0f}", f"at ₹{cost} per returned order", "#ef4444")
    kpi(m[1], "Potential savings", f"₹{mn['saved']:,.0f}", "if the best action is applied to risky orders", "#22c55e")
    kpi(m[2], "Orders to act on", f"{mn['act_orders']:,}", "High + Medium risk", "#6366f1")
    section("AI insights", "Auto-generated from your data")
    ic = st.columns(4)
    for col, (e, t_, d_) in zip(ic, insights(scored)):
        col.markdown(f'<div class="ins"><div class="t">{t_}</div><div class="d">{d_}</div></div>',
                     unsafe_allow_html=True)
    section("Risk breakdown", "Where the risk comes from")
    a, b = st.columns(2)
    with a:
        chart(donut(scored))
    with b:
        chart(risk_bar(scored, "payment_mode", "Avg risk % by payment mode"))
        chart(risk_bar(scored, "city_tier", "Avg risk % by city tier"))
    a, b = st.columns(2)
    with a:
        chart(risk_bar(scored, "courier_partner", "Avg risk % by courier"))
    with b:
        chart(risk_bar(scored, "product_category", "Avg risk % by product category"))
    tr = monthly_trend(scored)
    if tr is not None:
        section("Monthly RTO trend", "Predicted vs actual")
        long = tr.melt("month", [c for c in ["predicted_rto_pct", "actual_rto_pct"] if c in tr], "series", "pct")
        chart(alt.Chart(long).mark_line(point=True, strokeWidth=3).encode(
            x=alt.X("month:N", title=None), y=alt.Y("pct:Q", title="RTO %"),
            color=alt.Color("series:N", legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["month", "series", "pct"]).properties(height=280))

# ---------------------------------------------------------------- Scored orders
with t2:
    f1, f2 = st.columns([2, 1])
    sel = f1.multiselect("Filter by risk level", ["High", "Medium", "Low"], default=["High", "Medium"])
    q = f2.text_input("Search order ID / pincode")
    view = scored[scored.risk_level.isin(sel)].sort_values("rto_probability", ascending=False)
    if q:
        view = view[view.order_id.astype(str).str.contains(q, case=False) | view.pincode.str.contains(q)]
    st.write(f"**{len(view):,}** orders (showing top 1,000)")
    cols = ["order_id", "payment_mode", "order_value", "pincode", "rto_probability", "risk_level",
            "reasons", "best_action", "risk_after", "suggested_action"]
    st.dataframe(style_risk(view[cols].head(1000)), hide_index=True, width="stretch", column_config={
        "rto_probability": st.column_config.ProgressColumn("RTO risk", min_value=0, max_value=1, format="%.2f"),
        "risk_after": st.column_config.NumberColumn("Risk after action", format="%.2f"),
        "reasons": st.column_config.TextColumn("Why risky", width="large"),
        "suggested_action": st.column_config.TextColumn("All suggestions", width="large")})
    st.download_button("⬇ Download all scored orders (CSV)", scored.to_csv(index=False).encode(),
                       "scored_orders.csv", "text/csv")
    review_path = os.path.join(sdir, "review_queue.csv")
    if os.path.exists(review_path):
        section("Manual review queue", "High-risk orders held for seller review before dispatch")
        review_queue = pd.read_csv(review_path)
        st.dataframe(review_queue, hide_index=True, width="stretch", column_config={
            "risk": st.column_config.ProgressColumn("RTO risk", min_value=0, max_value=1, format="%.0%")})
    section("Top high-risk orders", "Why they are risky and what to do")
    for _, r in view[view.risk_level == "High"].head(5).iterrows():
        st.markdown(
            f'<div class="card" style="border-left:6px solid #ef4444;margin-bottom:10px">'
            f'<b>{html.escape(str(r.order_id))}</b> &nbsp;<span class="badge" style="background:#ef4444">'
            f'{r.rto_probability:.0%} High</span><br><small>Why: {html.escape(r.reasons)}</small><br>'
            f'<b>Best action:</b> {html.escape(r.best_action)} → risk drops to {r.risk_after:.0%}</div>',
            unsafe_allow_html=True)

# ---------------------------------------------------------------- Pincode + courier
with t3:
    pt = pincode_table(scored)
    section("Pincode-wise risk", "Average predicted risk per pincode")
    st.dataframe(pt, hide_index=True, width="stretch", column_config={
        "avg_risk_pct": st.column_config.ProgressColumn("Avg risk %", min_value=0, max_value=100, format="%.1f")})
    top = pt[pt.orders >= 5].head(10)
    heat = pt[pt.orders >= 5].head(20).copy()
    if len(heat):
        heat["measure"] = "Predicted RTO risk"
        section("Pincode risk heatmap", "Each row is a pincode; deeper color indicates higher estimated risk")
        chart(alt.Chart(heat).mark_rect(cornerRadius=5).encode(
            x=alt.X("measure:N", title=None, axis=None),
            y=alt.Y("pincode:N", sort=alt.EncodingSortField(field="avg_risk_pct", order="descending"), title=None),
            color=alt.Color("avg_risk_pct:Q", title="Risk %", scale=alt.Scale(scheme="orangered")),
            tooltip=["pincode", "orders", "avg_risk_pct"]).properties(
                title="Highest-risk pincodes · minimum 5 orders", height=max(180, 22 * len(heat))))
    chart(alt.Chart(top).mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6).encode(
        y=alt.Y("pincode:N", sort="-x", title=None), x=alt.X("avg_risk_pct:Q", title="Avg risk %"),
        color=alt.Color("avg_risk_pct:Q", scale=alt.Scale(scheme="orangered"), legend=None),
        tooltip=["pincode", "orders", "avg_risk_pct"]).properties(title="Top 10 riskiest pincodes", height=330))
    section("Smart courier recommendation", "Safest courier for each pincode")
    st.caption("For each pincode the model re-scores your orders with every courier and picks the safest one.")
    cr = courier_reco(scored, bundle)
    if len(cr):
        gain = cr[cr.improvement_pts > 0].improvement_pts.mean()
        st.success(f"Switching to the recommended courier lowers average risk by about "
                   f"**{gain:.1f} points** across {len(cr)} pincodes.", icon="🚚")
        st.dataframe(cr, hide_index=True, width="stretch")

# ---------------------------------------------------------------- Model evaluation
with t4:
    mp = os.path.join(ROOT, "outputs", "metrics.json")
    if os.path.exists(mp):
        mt = json.load(open(mp))
        st.write(f"**Selected model:** {mt['best_model']} · threshold {mt['threshold']} · "
                 f"test set {mt['test_size']} orders")
        c = st.columns(5)
        for col, k, clr in zip(c, ["accuracy", "precision", "recall", "f1", "roc_auc"],
                               ["#4f46e5", "#0ea5e9", "#22c55e", "#f59e0b", "#8b5cf6"]):
            kpi(col, k.replace("_", " "), f"{mt[k]:.3f}", "", clr)
        st.write("")
        a, b = st.columns(2)
        if "avg_precision" in mt:
            e = st.columns(2)
            kpi(e[0], "Average precision", f"{mt['avg_precision']:.3f}", "area under precision-recall curve", "#0ea5e9")
            kpi(e[1], "Brier score", f"{mt['brier']:.3f}", "lower = better calibrated", "#22c55e")
            st.write("")
        a2, b2 = st.columns(2)
        for col, f in [(a, "confusion_matrix.png"), (b, "roc_curve.png"), (a2, "pr_curve.png"), (b2, "calibration.png")]:
            p = os.path.join(ROOT, "outputs", f)
            if os.path.exists(p):
                col.image(p)
        cp = os.path.join(ROOT, "outputs", "model_comparison.csv")
        if os.path.exists(cp):
            st.subheader("Model comparison"); st.dataframe(pd.read_csv(cp), hide_index=True, width="stretch")
        fp = os.path.join(ROOT, "outputs", "feature_importance.csv")
        if os.path.exists(fp):
            fi = pd.read_csv(fp).head(10)
            chart(alt.Chart(fi).mark_bar(color="#6366f1", cornerRadiusTopRight=6, cornerRadiusBottomRight=6).encode(
                y=alt.Y("feature:N", sort="-x", title=None), x="importance:Q",
                tooltip=["feature", "importance"]).properties(title="Top features", height=320))
    else:
        st.warning("Run `python src/train_model.py` to generate the evaluation report.")

# ---------------------------------------------------------------- Single order + what-if
with t5:
    section("Predict one order", "Get the risk, the reasons and a what-if simulation")
    with st.form("single"):
        a, b, c = st.columns(3)
        pay = a.selectbox("Payment mode", ["COD", "Prepaid"])
        val = b.number_input("Order value (₹)", 100, 100000, 1500)
        disc = c.slider("Discount %", 0, 60, 10)
        pin = a.text_input("Pincode", "400001")
        tier = b.selectbox("City tier", ["Tier 1", "Tier 2", "Tier 3"], index=1)
        cat = c.selectbox("Product category", ["Fashion", "Electronics", "Beauty", "Home", "Books", "Grocery"])
        cour = a.selectbox("Courier", ["Delhivery", "BlueDart", "Ecom Express", "XpressBees"])
        prev = b.number_input("Previous orders", 0, 100, 1)
        prto = c.number_input("Previous RTOs", 0, 100, 0)
        addr = a.slider("Address quality (0-1)", 0.0, 1.0, 0.7)
        hour = b.slider("Order hour", 0, 23, 14)
        ph = c.text_input("Customer phone (optional)", "")
        go = st.form_submit_button("🔍 Predict RTO risk", type="primary")
    if go:
        one = pd.DataFrame([{"payment_mode": pay, "order_value": val, "discount_pct": disc, "pincode": pin,
                             "city_tier": tier, "product_category": cat, "courier_partner": cour,
                             "previous_orders": prev, "previous_rto_count": prto, "delivery_attempts": 1,
                             "address_quality_score": addr, "order_hour": hour, "customer_phone": ph}])
        r_df = score_orders(one, bundle, benchmark_map)
        r = r_df.iloc[0]
        clr, p = RISK_COLORS[r["risk_level"]], r["rto_probability"]
        a, b = st.columns([1, 1.5])
        with a:
            st.markdown(
                f'<div class="card"><div style="color:#94a3d8;font-size:.8rem;font-weight:700">RTO PROBABILITY</div>'
                f'<div style="font-size:3.2rem;font-weight:800;color:{clr};line-height:1.1">{p:.1%}</div>'
                f'<div class="gauge"><div style="width:{p * 100:.0f}%;background:{clr}"></div></div>'
                f'<span class="badge" style="background:{clr}">{r["risk_level"]} risk</span></div>',
                unsafe_allow_html=True)
            st.markdown(f"**🧠 Why:** {r['reasons']}")
            st.markdown(f"**✅ Best action:** {r['best_action']} → risk drops to **{r['risk_after']:.0%}**")
            st.markdown(f"**All suggestions:** {r['suggested_action']}")
        with b:
            wi = whatif(r_df, bundle)
            chart(alt.Chart(wi).mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6).encode(
                y=alt.Y("scenario:N", sort=None, title=None),
                x=alt.X("risk_pct:Q", title="RTO risk %", scale=alt.Scale(domain=[0, 100])),
                color=alt.condition(alt.datum.scenario == "Current order", alt.value("#ef4444"), alt.value("#22c55e")),
                tooltip=["scenario", "risk_pct"]).properties(title="What-if simulator: how risk changes", height=320))
        if r["risk_level"] == "High" and auto_single:
            ok, info = handle_high_risk(cfg, r, msg_lang, sdir)
            (st.success if ok else st.error)(f"High-risk action: {info}")

# ---------------------------------------------------------------- Live feed
with t6:
    section("Live order feed", "Orders arrive and are scored in real time")
    st.caption("Orders arrive one by one, get scored instantly, and High-risk orders raise an alert "
               "(and a WhatsApp message if auto-send is enabled in Settings).")
    a, b = st.columns(2)
    n_live = a.slider("Orders to stream", 5, 30, 10)
    gap = b.slider("Seconds per order", 0.1, 2.0, 0.6)
    if st.button("▶ Start live feed", type="primary"):
        slots = [c.empty() for c in st.columns(3)]
        table = st.empty()
        feed, hi, rs = [], 0, 0.0
        for _, r in scored.sample(min(n_live, len(scored))).iterrows():
            hi += r.risk_level == "High"; rs += r.rto_probability
            row = {"order_id": r.order_id, "payment_mode": r.payment_mode, "order_value": r.order_value,
                   "rto_probability": r.rto_probability, "risk_level": r.risk_level, "action": r.best_action,
                   "whatsapp": ""}
            if r.risk_level == "High":
                st.toast(f"🚨 High-risk order {r.order_id} ({r.rto_probability:.0%})", icon="🚨")
                if auto_single:
                    ok, info = handle_high_risk(cfg, r, msg_lang, sdir)
                    row["whatsapp"] = info
            feed.insert(0, row)
            slots[0].markdown(kpi_html("Orders processed", len(feed), "so far", "#4f46e5"), unsafe_allow_html=True)
            slots[1].markdown(kpi_html("High-risk alerts", hi, "need action", "#ef4444"), unsafe_allow_html=True)
            slots[2].markdown(kpi_html("Avg risk", f"{rs / len(feed):.0%}", "of this stream", "#f59e0b"),
                              unsafe_allow_html=True)
            table.dataframe(style_risk(pd.DataFrame(feed)), hide_index=True, width="stretch", column_config={
                "rto_probability": st.column_config.ProgressColumn("RTO risk", min_value=0, max_value=1, format="%.2f")})
            time.sleep(gap)
        st.success(f"Live feed finished: {len(feed)} orders, {hi} high-risk alerts.")


# ---------------------------------------------------------------- COD Gatekeeper
with t7:
    section("COD Gatekeeper", "Decide at checkout: allow COD, take a partial advance, or prepaid only")
    st.markdown("**1. Cost-aware optimizer:** finds the risk cut-off that earns the most money")
    a, b, c, d = st.columns(4)
    rc = a.number_input("Cost of one RTO (₹)", 50, 5000, int(cost), step=50)
    mg = b.slider("Profit margin %", 5, 60, 20)
    dr = c.slider("Customers lost when forced to prepay %", 0, 80, 25)
    sr = d.slider("RTOs avoided on affected orders %", 10, 100, 60)
    curve, best = optimize(scored, rc, mg / 100, dr / 100, sr / 100)
    pol_path = os.path.join(sdir, "policy.json")
    pol = load_policy(pol_path)
    if curve is None:
        st.info("No COD orders in this data.")
        t_pre = pol["t_prepaid"]
    else:
        dflt = curve.iloc[(curve.threshold - 0.5).abs().argmin()]
        k = st.columns(3)
        kpi(k[0], "Best cut-off", f"{best.threshold:.2f}", "prepaid-only above this risk", "#6366f1")
        kpi(k[1], "Net gain at best", f"₹{best.net_gain:,.0f}", f"{int(best.orders_affected)} COD orders affected", "#22c55e")
        kpi(k[2], "Net gain at default 0.50", f"₹{dflt.net_gain:,.0f}", "what a fixed cut-off earns", "#f59e0b")
        line = alt.Chart(curve).mark_line(color="#22d3ee", strokeWidth=3).encode(
            x=alt.X("threshold:Q", title="Prepaid-only cut-off (risk)"), y=alt.Y("net_gain:Q", title="Net gain (₹)"))
        rule = alt.Chart(pd.DataFrame({"t": [float(best.threshold)]})).mark_rule(color="#f59e0b", strokeDash=[6, 4]).encode(x="t:Q")
        chart((line + rule).properties(height=260))
        t_pre = float(round(best.threshold, 2))
    st.markdown("**2. Gatekeeper policy**")
    p1, p2, p3 = st.columns(3)
    t_pre = p1.number_input("Prepaid only if risk ≥", 0.05, 0.99, t_pre, 0.01)
    t_adv = p2.number_input("Partial advance if risk ≥", 0.05, 0.99, float(min(pol["t_advance"], t_pre)), 0.01)
    adv_pct = p3.number_input("Advance %", 10, 100, int(pol["advance_pct"]), 5)
    if st.button("💾 Save policy (used by the checkout API)"):
        newp = {"t_prepaid": t_pre, "t_advance": t_adv, "advance_pct": int(adv_pct)}
        save_policy(newp, pol_path); save_policy(newp)
        st.success("Policy saved.")
    cod = scored[scored.payment_mode == "COD"]
    if len(cod):
        dec = cod.rto_probability.map(lambda p: decide(p, "COD", t_pre, t_adv, adv_pct)[0])
        k = st.columns(3)
        kpi(k[0], "Allow COD", f"{(dec == 'Allow COD').sum():,}", "low risk", "#22c55e")
        kpi(k[1], "Partial advance", f"{dec.str.startswith('Partial').sum():,}", f"{adv_pct}% paid online", "#f59e0b")
        kpi(k[2], "Prepaid only", f"{(dec == 'Prepaid only').sum():,}", "COD hidden at checkout", "#ef4444")
    st.markdown("**3. Checkout simulator**")
    with st.form("gate"):
        a, b, c = st.columns(3)
        g_val = a.number_input("Order value (₹)", 100, 100000, 3500)
        g_pin = b.text_input("Pincode", "800001")
        g_tier = c.selectbox("City tier", ["Tier 1", "Tier 2", "Tier 3"], index=2)
        g_prto = a.number_input("Customer's previous RTOs", 0, 50, 1)
        g_addr = b.slider("Address quality", 0.0, 1.0, 0.5)
        g_cat = c.selectbox("Category", ["Fashion", "Electronics", "Beauty", "Home", "Books", "Grocery"])
        gate_go = st.form_submit_button("🛒 Run gatekeeper", type="primary")
    if gate_go:
        one = pd.DataFrame([{"order_id": "CHECKOUT-1", "payment_mode": "COD", "order_value": g_val, "pincode": g_pin,
                             "city_tier": g_tier, "previous_rto_count": g_prto, "address_quality_score": g_addr,
                             "product_category": g_cat}])
        r = score_orders(one, bundle, benchmark_map).iloc[0]
        resp = response_for(r, {"t_prepaid": t_pre, "t_advance": t_adv, "advance_pct": int(adv_pct)})
        clr = {"Allow COD": "#22c55e"}.get(resp["decision"], "#ef4444" if resp["decision"] == "Prepaid only" else "#f59e0b")
        a, b = st.columns([1, 1.3])
        a.markdown(f'<div class="card"><div style="color:#94a3d8;font-size:.8rem;font-weight:700">CHECKOUT DECISION</div>'
                   f'<div style="font-size:2rem;font-weight:800;color:{clr}">{resp["decision"]}</div>'
                   f'<div>Risk: <b>{resp["rto_probability"]:.0%}</b> ({resp["risk_level"]})</div>'
                   f'<div style="color:#94a3d8">{resp["decision_detail"]}</div></div>', unsafe_allow_html=True)
        b.markdown("API response for this order:"); b.json(resp)
# ---------------------------------------------------------------- WhatsApp workflow
with t8:
    section("WhatsApp Workflow", "Order scored → WhatsApp → simulated reply → status update")
    st.caption("Replies are simulated for demonstration; this build does not receive actual WhatsApp replies.")
    spath = os.path.join(sdir, "status.json")
    stt = json.load(open(spath)) if os.path.exists(spath) else {}
    hi = scored[scored.risk_level == "High"].sort_values("rto_probability", ascending=False)
    n_board = st.slider("Orders on the board", 5, 50, 20)
    board = hi.head(n_board).copy()
    a, b = st.columns(2)
    if a.button("📲 Send confirmation to these orders", type="primary"):
        n = 0
        for _, r in board[~board.order_id.isin(stt)].iterrows():
            ok, info = send_and_log(cfg, r, msg_lang, sdir)
            audit_action(sdir, r, "WhatsApp confirmation", "Sent" if ok else "Failed", info)
            if ok:
                stt[r.order_id] = "Messaged"; n += 1
        st.success(f"{n} orders messaged ({'dry run, nothing really sent' if cfg['dry_run'] else 'live'}).")
    if b.button("🎲 Simulate customer replies"):
        import random
        for o, v in list(stt.items()):
            if v == "Messaged":
                stt[o] = random.choices(["Confirmed", "Cancelled", "Messaged"], [0.6, 0.2, 0.2])[0]
                matching = scored[scored.order_id.astype(str) == str(o)]
                if len(matching) and stt[o] != "Messaged":
                    audit_action(sdir, matching.iloc[0], "Simulated customer reply", stt[o],
                                 "Demonstration only; not a real customer response")
    json.dump(stt, open(spath, "w"))
    board["status"] = board.order_id.map(lambda o: stt.get(o, "High risk"))
    k = st.columns(5)
    msg_n = int((board.status != "High risk").sum()); conf = int((board.status == "Confirmed").sum())
    canc = int((board.status == "Cancelled").sum())
    kpi(k[0], "High-risk on board", len(board), "", "#ef4444")
    kpi(k[1], "Messaged", msg_n, "", "#6366f1")
    kpi(k[2], "Confirmed", conf, "customer said YES", "#22c55e")
    kpi(k[3], "Cancelled", canc, "customer said NO", "#f59e0b")
    kpi(k[4], "RTO cost avoided", f"₹{canc * cost:,.0f}", "cancelled before shipping", "#0ea5e9")
    st.write("")
    smap = {"High risk": "background-color:#7f1d1d;color:#fecaca", "Messaged": "background-color:#1e3a8a;color:#bfdbfe",
            "Confirmed": "background-color:#14532d;color:#bbf7d0", "Cancelled": "background-color:#78350f;color:#fde68a"}
    show = board[["order_id", "rto_probability", "payment_mode", "customer_phone", "status", "best_action"]]
    sty = show.style
    st.dataframe((getattr(sty, "map", None) or sty.applymap)(lambda v: smap.get(v, ""), subset=["status"]),
                 hide_index=True, width="stretch",
                 column_config={"rto_probability": st.column_config.NumberColumn(format="%.2f")})
    st.caption("Message preview: " + customer_message(board.iloc[0], msg_lang) if len(board) else "")
    section("🧾 Message log", "Every message this workflow sent")
    lg = read_log(os.path.join(sdir, "message_log.csv"))
    if len(lg):
        st.dataframe(lg, hide_index=True, width="stretch")
    else:
        st.caption("No messages yet.")
    api_log = os.path.join(ROOT, "data", "api_message_log.csv")
    if os.path.exists(api_log):
        st.markdown("**Triggered by the checkout API:**")
        st.dataframe(pd.read_csv(api_log).iloc[::-1], hide_index=True, width="stretch")
# ---------------------------------------------------------------- Fraud check
with t9:
    section("Fake / suspicious order detector", "Isolation Forest (anomaly model) + business rules, separate from RTO risk")
    fr = detect_fraud(scored)
    k = st.columns(3)
    kpi(k[0], "Suspicious", f"{(fr.fraud_flag == 'Suspicious').sum():,}", "review before shipping", "#ef4444")
    kpi(k[1], "Watch", f"{(fr.fraud_flag == 'Watch').sum():,}", "one warning sign", "#f59e0b")
    kpi(k[2], "Normal", f"{(fr.fraud_flag == 'Normal').sum():,}", "", "#22c55e")
    st.write("")
    fsel = st.multiselect("Show", ["Suspicious", "Watch"], default=["Suspicious"])
    fv = fr[fr.fraud_flag.isin(fsel)].sort_values("fraud_score", ascending=False)
    st.dataframe(fv[["order_id", "fraud_flag", "fraud_score", "fraud_reasons", "payment_mode", "order_value",
                     "rto_probability", "customer_phone"]].head(500), hide_index=True, width="stretch",
                 column_config={"fraud_score": st.column_config.ProgressColumn("Fraud score", min_value=0, max_value=100, format="%d")})
    st.caption("Rules: same phone on 3+ orders, late-night high-value COD, heavy discount for first-time COD buyer, "
               "very poor address, repeat RTO customer.")

# ---------------------------------------------------------------- Copilot
with t10:
    section("Seller Copilot", "Ask questions about your orders in plain language")
    st.caption("Answers use built-in analytics from your current order data. No external AI key or service is required.")
    hist = st.session_state.setdefault("chat", [])
    if st.button("Clear conversation", key="clear_copilot"):
        st.session_state["chat"] = []
        st.rerun()
    q = st.chat_input("Ask: Which pincodes should I avoid?")
    if q:
        hist.append({"role": "user", "content": q})
        ans = answer_rules(q, scored, cost)
        hist.append({"role": "assistant", "content": ans})
    if not hist:
        st.info("Try: Which pincodes should I avoid? · Which courier is safest? · COD vs prepaid? · "
                "Why are my orders risky? · What is the risk for ORD10123? · Which category is riskiest? · "
                "How much money am I losing?", icon="💬")
        st.caption("Pincode and savings answers are model-based estimates. Use location as one signal, not as the sole reason to block customers.")
    for m in hist:
        st.chat_message(m["role"]).markdown(m["content"])

# ---------------------------------------------------------------- Reports
with t11:
    section("Seller report", "Before / after RTO and savings, ready to download")
    ba = before_after(scored, cost)
    k = st.columns(4)
    kpi(k[0], "RTO before", f"{ba['before_pct']:.1f}%", "expected, no action", "#ef4444")
    kpi(k[1], "RTO after", f"{ba['after_pct']:.1f}%", "with best action on risky orders", "#22c55e")
    kpi(k[2], "RTOs avoided", f"{ba['rto_avoided']:.0f}", "orders", "#6366f1")
    kpi(k[3], "Estimated saving", f"₹{ba['saved']:,.0f}", f"at ₹{cost} per RTO", "#f59e0b")
    st.caption("A model-based simulation on this data. Only a real pilot can confirm the true RTO reduction.")
    if st.button("🛠 Build report files", type="primary"):
        st.session_state["rep"] = (build_excel(scored, cost), build_pdf(scored, cost))
    if "rep" in st.session_state:
        d1, d2 = st.columns(2)
        d1.download_button("⬇ Excel report (.xlsx)", st.session_state["rep"][0], "rto_report.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        d2.download_button("⬇ PDF report (.pdf)", st.session_state["rep"][1], "rto_report.pdf", "application/pdf")

# ---------------------------------------------------------------- Pilot, fairness, and model operations
with t12:
    section("Pilot, fairness & model health",
            "Tools for collecting real outcomes and reviewing model behavior; synthetic demo outcomes are not evidence.")
    pilot_path = os.path.join(sdir, "pilot_orders.csv")
    audit_path = os.path.join(sdir, "action_audit.csv")
    pilot_tab, fairness_tab, health_tab, audit_tab = st.tabs(
        ["A/B pilot", "Fairness review", "Feedback & retraining", "Action audit"])

    with pilot_tab:
        st.markdown("#### Randomized pilot assignment")
        st.caption("New orders are assigned once to Control or Intervention and persisted. Record whether the suggested intervention was actually applied, then upload verified delivered/RTO outcomes.")
        if st.button("Add current orders to pilot", type="primary"):
            pilot_df, added = append_pilot_orders(scored, pilot_path, user["id"])
            st.success(f"Added {added} new orders to the pilot; existing assignments were preserved.")
            if added:
                append_audit(audit_path, "BATCH", "Pilot assignment", None,
                             "Control / Intervention randomized", "Assignment is not proof intervention was applied.")
            st.rerun()
        if os.path.exists(pilot_path):
            pilot_df = pd.read_csv(pilot_path, dtype={"order_id": str})
        else:
            pilot_df = pd.DataFrame(columns=[
                "order_id", "group", "assigned_at", "risk", "payment_mode", "order_value",
                "pincode", "action", "action_applied", "actual_rto"])
        st.download_button("Download pilot assignments / feedback template",
                           pilot_df.to_csv(index=False).encode(), "pilot_orders_feedback.csv", "text/csv")
        feedback_up = st.file_uploader(
            "Upload feedback CSV with order_id,is_rto and optional action_applied",
            type="csv", key="pilot_feedback_upload")
        if feedback_up is not None and st.button("Apply verified outcomes", key="apply_pilot_feedback"):
            try:
                feedback_df = pd.read_csv(feedback_up, dtype={"order_id": str})
                updated_pilot = update_pilot_outcomes(pilot_df, feedback_df)
                updated_pilot.to_csv(pilot_path, index=False)
                before_ids = set(pilot_df["order_id"].astype(str)) if len(pilot_df) else set()
                for row in updated_pilot[updated_pilot["order_id"].astype(str).isin(
                        set(feedback_df["order_id"].astype(str)))].itertuples():
                    if str(row.order_id) in before_ids:
                        append_audit(audit_path, row.order_id, "Pilot outcome recorded",
                                     row.risk, "RTO" if str(row.actual_rto) == "1" else "Delivered",
                                     f"Group: {row.group}; action_applied: {row.action_applied}")
                st.success("Matched feedback outcomes were saved.")
                st.rerun()
            except (ValueError, pd.errors.ParserError, KeyError) as e:
                st.error(f"Could not apply feedback: {e}")
        if len(pilot_df):
            metrics = pilot_metrics(pilot_df)
            c, i = metrics.get("control", {}), metrics.get("intervention", {})
            cards = st.columns(3)
            cards[0].metric("Control outcomes", c.get("orders", 0))
            cards[1].metric("Intervention outcomes", i.get("orders", 0))
            delta = None
            if metrics.get("relative_rto_change_pct") is not None:
                delta = f"{metrics['relative_rto_change_pct']:+.1f}% vs control"
            cards[2].metric("Observed RTO rate · control",
                            f"{c['rto_rate']:.1%}" if c.get("rto_rate") is not None else "Awaiting outcomes")
            st.metric("Observed RTO rate · intervention",
                      f"{i['rto_rate']:.1%}" if i.get("rto_rate") is not None else "Awaiting outcomes",
                      delta=delta)
            if i.get("action_applied_rate") is not None:
                st.caption(f"Intervention actually applied to {i['action_applied_rate']:.1%} of intervention-group orders with outcomes.")
            st.caption("This is an observational project pilot summary. Small or non-randomized samples cannot establish causality; verify assignments, interventions, and outcomes before drawing conclusions.")
            st.dataframe(pilot_df, hide_index=True, width="stretch")
        else:
            st.info("No pilot orders yet. Add current orders to create the control and intervention groups.")

    with fairness_tab:
        st.markdown("#### Fairness and location-proxy review")
        st.warning("Pincode and city tier are location proxies, not protected-class fairness measurements. Do not block customers solely due to location; review individual order signals and validate against consented real outcomes.")
        group_col = st.selectbox("Compare groups", ["city_tier", "pincode"], format_func=lambda key: {
            "city_tier": "City tier", "pincode": "Pincode"}[key])
        min_group_n = st.number_input("Minimum orders per group", min_value=2, max_value=100, value=5)
        fairness = fairness_summary(scored, group_col, int(min_group_n))
        if len(fairness):
            st.dataframe(fairness, hide_index=True, width="stretch")
            if len(fairness) > 1:
                low_rate = float(fairness["high_risk_order_pct"].min())
                high_rate = float(fairness["high_risk_order_pct"].max())
                st.caption(f"High-risk flag-rate spread across shown groups: {high_rate - low_rate:.1f} percentage points. This descriptive comparison is not a fairness certification.")
        else:
            st.info("No groups meet the selected minimum order count.")
        st.caption("No sensitive demographic attributes are collected or inferred by this report. Use it as a prompt for human review, not as proof the model is fair.")

    with health_tab:
        st.markdown("#### Outcome feedback and calibration monitor")
        current_pilot = (pd.read_csv(pilot_path, dtype={"order_id": str})
                         if os.path.exists(pilot_path) else pd.DataFrame())
        monitor = drift_summary(current_pilot)
        st.info(monitor["status"])
        if monitor.get("orders"):
            m1, m2, m3 = st.columns(3)
            m1.metric("Labeled orders", monitor["orders"])
            if "actual_rate" in monitor:
                m2.metric("Observed RTO", f"{monitor['actual_rate']:.1%}")
                m3.metric("Mean predicted risk", f"{monitor['predicted_rate']:.1%}",
                          delta=f"{monitor['gap']:+.1%} observed minus predicted")
        st.caption("This lightweight calibration-gap check needs at least 30 labeled pilot outcomes; it is not a full feature-drift detector.")
        st.markdown("#### Retrain using real labeled historical orders")
        st.caption("Upload a standardized CSV with an is_rto column (1=RTO, 0=delivered), at least 100 rows and at least 5 examples of each class. Training replaces this app folder's active model and evaluation reports.")
        training_up = st.file_uploader("Labeled historical orders CSV", type="csv", key="retrain_upload")
        confirm_real = st.checkbox("I confirm these are real, authorized seller records with verified outcomes.")
        if st.button("Train and replace active model", disabled=not (training_up and confirm_real),
                     key="retrain_model"):
            training_path = os.path.join(sdir, "training_upload.csv")
            try:
                training_df = pd.read_csv(training_up)
                if "is_rto" not in [str(c).strip().lower().replace(" ", "_") for c in training_df.columns]:
                    raise ValueError("CSV must include an is_rto column (1=RTO, 0=delivered).")
                label_col = next(c for c in training_df.columns
                                 if str(c).strip().lower().replace(" ", "_") == "is_rto")
                labels = pd.to_numeric(training_df[label_col], errors="coerce")
                counts = labels.value_counts()
                if len(training_df) < 100 or not labels.isin([0, 1]).all() or counts.get(0, 0) < 5 or counts.get(1, 0) < 5:
                    raise ValueError("Need at least 100 rows, valid 0/1 labels, and 5 or more examples of each class.")
                training_df.to_csv(training_path, index=False)
                from train_model import main as train_model
                with st.spinner("Training and evaluating on your labeled dataset..."):
                    train_model(training_path)
                get_bundle.clear()
                get_scored.clear()
                st.success("Model and evaluation reports updated from the uploaded labeled dataset.")
                st.rerun()
            except (ValueError, OSError, KeyError) as e:
                st.error(f"Training could not complete: {e}")
            finally:
                if os.path.exists(training_path):
                    os.remove(training_path)
        st.warning("The active model is shared by this local project installation. Back up the current model before retraining if you need to preserve it.")

    with audit_tab:
        st.markdown("#### Action audit trail")
        st.caption("Logs recorded messages, manual-review actions, simulated replies, pilot assignments, and labeled pilot outcomes for this seller account.")
        if os.path.exists(audit_path):
            audit_df = pd.read_csv(audit_path)
            st.dataframe(audit_df.iloc[::-1].head(1000), hide_index=True, width="stretch")
            st.download_button("Download audit trail CSV", audit_df.to_csv(index=False).encode(),
                               "action_audit.csv", "text/csv")
        else:
            st.info("No seller actions have been recorded yet.")
