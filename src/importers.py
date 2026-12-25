"""Import Shopify / WooCommerce order exports (or any CSV) into the standard schema."""
import re
import pandas as pd

TIER1 = {"mumbai", "delhi", "new delhi", "bengaluru", "bangalore", "hyderabad", "chennai", "kolkata", "pune", "ahmedabad"}
TIER2 = {"jaipur", "lucknow", "indore", "nagpur", "surat", "bhopal", "kochi", "chandigarh", "coimbatore", "vadodara",
         "nashik", "kolhapur", "visakhapatnam", "patna", "thane", "noida", "gurgaon", "gurugram"}
ALIASES = {"zip": "pincode", "pin": "pincode", "postal_code": "pincode", "postcode": "pincode", "amount": "order_value",
           "total": "order_value", "payment": "payment_mode", "phone": "customer_phone", "mobile": "customer_phone",
           "order_no": "order_id", "date": "order_date"}


def _col(df, *names):
    low = {c.lower().strip(): c for c in df.columns}
    for n in names:
        if n.lower() in low:
            return df[low[n.lower()]]
    return None


def _tier(city):
    c = str(city).strip().lower()
    return "Tier 1" if c in TIER1 else ("Tier 2" if c in TIER2 else "Tier 3")


def _pay(x):
    s = str(x).lower()
    return "COD" if any(k in s for k in ["cod", "cash on delivery", "cash"]) else "Prepaid"


def _pin(x):
    return re.sub(r"\D", "", str(x))[:6]


def _num(x):
    return pd.to_numeric(x.astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce")


def detect_platform(df):
    cols = {c.lower().strip() for c in df.columns}
    if "financial status" in cols and ({"shipping zip", "lineitem name"} & cols):
        return "Shopify export"
    if {"order total", "shipping postcode", "payment method title", "order number"} & cols and "pincode" not in cols:
        return "WooCommerce export"
    return "Standard"


def _flag_rto(df, *cols):
    s = None
    for c in cols:
        x = _col(df, c)
        if x is not None:
            m = x.astype(str).str.lower().str.contains(r"rto|return", regex=True)
            s = m if s is None else (s | m)
    return None if s is None else s.astype(int)


def _build(df, ids, date, pay, val, pin, city, phone, rto):
    out = pd.DataFrame({"order_id": ids, "order_date": date, "payment_mode": pay.map(_pay) if pay is not None else "COD",
                        "order_value": _num(val), "pincode": pin.map(_pin) if pin is not None else "000000",
                        "city": city if city is not None else "", "customer_phone": phone if phone is not None else ""})
    out["city_tier"] = out["city"].map(_tier)
    if rto is not None:
        out["is_rto"] = rto.values
    return out


def import_orders(df, fmt="Auto-detect"):
    """Returns (standard_df, detected_name)."""
    plat = detect_platform(df) if fmt == "Auto-detect" else fmt
    cols = {c.lower().strip() for c in df.columns}
    if plat == "Shopify export" and "name" not in cols:
        plat = "Standard (this is not a Shopify export)"
    if plat == "WooCommerce export" and not ({"order id", "order number"} & cols):
        plat = "Standard (this is not a WooCommerce export)"
    if plat == "Shopify export":
        d = df.drop_duplicates(subset=[c for c in df.columns if c.lower() == "name"][:1])
        pay = _col(d, "Payment Method", "Payment Gateway")
        if pay is None:
            pay = _col(d, "Financial Status")
        return _build(d, _col(d, "Name"), _col(d, "Created at"), pay, _col(d, "Total"), _col(d, "Shipping Zip"),
                      _col(d, "Shipping City"), _col(d, "Shipping Phone", "Phone", "Billing Phone"),
                      _flag_rto(d, "Tags", "Cancel Reason", "Fulfillment Status")), plat
    if plat == "WooCommerce export":
        return _build(df, _col(df, "Order ID", "Order Number"), _col(df, "Order Date"),
                      _col(df, "Payment Method Title", "Payment Method"), _col(df, "Order Total", "Order Total Amount"),
                      _col(df, "Shipping Postcode", "Billing Postcode"), _col(df, "Shipping City", "Billing City"),
                      _col(df, "Billing Phone", "Phone"), _flag_rto(df, "Status", "Order Status")), plat
    d = df.copy()
    d.columns = [ALIASES.get(c.lower().strip().replace(" ", "_"), c) for c in d.columns]
    return d, (plat if plat.startswith("Standard") else "Standard")
