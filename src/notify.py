"""Module 7: WhatsApp alerts for high-risk orders."""
import re
from urllib.parse import quote

import requests


def clean_phone(p, cc="91"):
    d = re.sub(r"\D", "", str(p or ""))
    if len(d) == 10:
        d = cc + d
    return d if len(d) >= 11 else ""


LANGS = {"English": "en", "हिन्दी (Hindi)": "hi", "मराठी (Marathi)": "mr"}


def customer_message(r, lang="en"):
    cod = r["payment_mode"] == "COD"
    v = f"{r['order_value']:,.0f}"
    if lang == "hi":
        return (f"नमस्कार! आपका ऑर्डर {r['order_id']} (₹{v}, {r['payment_mode']}) भेजने के लिए तैयार है। "
                f"कृपया पुष्टि के लिए YES लिखकर भेजें। " + ("ऑनलाइन भुगतान करने पर 5% की छूट पाएं!" if cod else "धन्यवाद!"))
    if lang == "mr":
        return (f"नमस्कार! तुमची ऑर्डर {r['order_id']} (₹{v}, {r['payment_mode']}) पाठवण्यासाठी तयार आहे. "
                f"कृपया खात्री करण्यासाठी YES लिहून पाठवा. " + ("ऑनलाइन पैसे भरल्यास 5% सूट मिळवा!" if cod else "धन्यवाद!"))
    return (f"Hi! Your order {r['order_id']} (Rs {v}, {r['payment_mode']}) is ready to ship. "
            f"Please reply YES to confirm your order and delivery address. "
            + ("Pay online now and get 5% off!" if cod else "Thank you!"))


def wa_link(phone, text):
    phone = clean_phone(phone)
    return f"https://wa.me/{phone}?text={quote(text)}" if phone else f"https://wa.me/?text={quote(text)}"


def seller_alert(scored, top=10):
    high = scored[scored.risk_level == "High"].sort_values("rto_probability", ascending=False)
    lines = [f"RTO ALERT: {len(high)} high-risk orders (Rs {high['order_value'].sum():,.0f} at risk)."]
    for _, r in high.head(top).iterrows():
        lines.append(f"- {r['order_id']} | {r['rto_probability']:.0%} | {r['payment_mode']} | pin {r['pincode']}")
    if len(high) > top:
        lines.append(f"...and {len(high) - top} more. Open the dashboard.")
    return "\n".join(lines)


def send_twilio(sid, token, from_number, to_number, body):
    """Send WhatsApp via Twilio. from_number e.g. +14155238886 (sandbox)."""
    to = clean_phone(to_number)
    if not (sid and token and to):
        return False, "Fill Twilio SID, token and a valid seller number."
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = {"From": f"whatsapp:{from_number}", "To": f"whatsapp:+{to}", "Body": body[:1500]}
    try:
        r = requests.post(url, data=data, auth=(sid, token), timeout=20)
        return (r.status_code in (200, 201)), (f"Sent to +{to}" if r.status_code in (200, 201) else r.text[:300])
    except Exception as e:
        return False, str(e)


# ---------- Meta WhatsApp Cloud API (auto-trigger to customers) ----------
import pandas as pd


def send_meta(cfg, phone, text, row=None):
    """Send one WhatsApp message to a customer via Meta Cloud API.
    cfg keys: token, phone_id, mode ('template'|'text'), template, lang, nvars, dry_run"""
    to = clean_phone(phone)
    if not to:
        return False, "No valid customer phone"
    if cfg.get("dry_run", True):
        return True, f"DRY RUN: would send to +{to}"
    if not (cfg.get("token") and cfg.get("phone_id")):
        return False, "Fill Meta access token and Phone number ID"
    if cfg.get("mode") == "template":
        params = []
        if row is not None and cfg.get("nvars", 0) > 0:
            vals = [str(row["order_id"]), f"Rs {row['order_value']:,.0f}"][: cfg["nvars"]]
            params = [{"type": "body", "parameters": [{"type": "text", "text": v} for v in vals]}]
        payload = {"messaging_product": "whatsapp", "to": to, "type": "template",
                   "template": {"name": cfg.get("template", "hello_world"),
                                "language": {"code": cfg.get("lang", "en_US")}, "components": params}}
    else:
        payload = {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:1500]}}
    try:
        r = requests.post(f"https://graph.facebook.com/v25.0/{cfg['phone_id']}/messages",
                          headers={"Authorization": f"Bearer {cfg['token']}"}, json=payload, timeout=20)
        return (r.status_code == 200), (f"Sent to +{to}" if r.status_code == 200 else r.text[:300])
    except Exception as e:
        return False, str(e)


def trigger_bulk(scored, cfg, sent, limit=5):
    """Trigger: for each High-risk order not yet messaged, send one WhatsApp message."""
    rows = []
    high = scored[scored.risk_level == "High"].sort_values("rto_probability", ascending=False)
    for _, r in high.iterrows():
        if r["order_id"] in sent:
            continue
        if len(rows) >= limit:
            break
        ok, info = send_meta(cfg, r["customer_phone"], customer_message(r), r)
        if ok and not cfg.get("dry_run", True):
            sent.add(r["order_id"])
        rows.append({"order_id": r["order_id"], "risk": f"{r['rto_probability']:.0%}",
                     "status": "OK" if ok else "FAILED", "detail": info})
    return pd.DataFrame(rows)
