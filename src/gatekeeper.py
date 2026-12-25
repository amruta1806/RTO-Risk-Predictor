"""COD Gatekeeper: checkout decision engine (used by the dashboard and the API)."""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLICY_PATH = os.path.join(ROOT, "data", "policy.json")
DEFAULT_POLICY = {"t_prepaid": 0.50, "t_advance": 0.30, "advance_pct": 30}


def load_policy(path=POLICY_PATH):
    try:
        return {**DEFAULT_POLICY, **json.load(open(path))}
    except Exception:
        return dict(DEFAULT_POLICY)


def save_policy(p, path=POLICY_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(p, open(path, "w"), indent=2)


def decide(prob, payment_mode, t_prepaid, t_advance, advance_pct=30):
    """Returns (decision, detail)."""
    if payment_mode != "COD":
        return "Allow (prepaid)", "Prepaid order, ship normally"
    if prob >= t_prepaid:
        return "Prepaid only", "Hide COD at checkout; offer 5% off for paying online"
    if prob >= t_advance:
        return f"Partial advance {advance_pct}%", f"Allow COD after the customer pays {advance_pct}% online"
    return "Allow COD", "Low risk, allow Cash on Delivery"


def response_for(row, policy):
    dec, det = decide(float(row["rto_probability"]), row["payment_mode"], policy["t_prepaid"],
                      policy["t_advance"], policy["advance_pct"])
    return {"order_id": str(row["order_id"]), "rto_probability": float(row["rto_probability"]),
            "risk_level": row["risk_level"], "decision": dec, "decision_detail": det,
            "reasons": row["reasons"], "best_action": row["best_action"],
            "risk_after_best_action": float(row["risk_after"])}
