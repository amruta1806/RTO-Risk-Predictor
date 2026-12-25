"""Send a WhatsApp confirmation and write it to the message log."""
import os, sys, time
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from notify import customer_message, send_meta

LOG_COLS = ["time", "order_id", "phone", "language", "mode", "ok", "detail"]


def log_message(sdir, row):
    if not sdir:
        return
    os.makedirs(sdir, exist_ok=True)
    path = os.path.join(sdir, "message_log.csv")
    pd.DataFrame([row], columns=LOG_COLS).to_csv(path, mode="a", header=not os.path.exists(path), index=False)


def read_log(path):
    return pd.read_csv(path, dtype=str).iloc[::-1] if os.path.exists(path) else pd.DataFrame(columns=LOG_COLS)


def send_and_log(cfg, row, lang="en", sdir=None):
    ok, info = send_meta(cfg, row["customer_phone"], customer_message(row, lang), row)
    log_message(sdir, {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "order_id": row["order_id"],
                       "phone": row["customer_phone"], "language": lang,
                       "mode": "dry-run" if cfg.get("dry_run", True) else "live", "ok": ok, "detail": info})
    return ok, info
