"""Checkout API. Run: python src/api.py [port]; POST /score with an X-API-Key header."""
import hmac, json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gatekeeper import load_policy, response_for
from notify import send_meta
from predict import load_bundle, score_orders

BUNDLE = None
API_KEY = ""


def valid_api_key(supplied):
    return bool(API_KEY) and hmac.compare_digest(str(supplied or ""), API_KEY)


def wa_cfg():
    """Auto WhatsApp from the API is OFF unless env AUTO_WHATSAPP=1 (dry run unless WHATSAPP_LIVE=1)."""
    return {"enabled": os.environ.get("AUTO_WHATSAPP") == "1", "dry_run": os.environ.get("WHATSAPP_LIVE") != "1",
            "token": os.environ.get("META_TOKEN", ""), "phone_id": os.environ.get("META_PHONE_ID", ""),
            "mode": "template", "template": os.environ.get("META_TEMPLATE", "hello_world"), "lang": "en_US", "nvars": 0}


def auto_whatsapp(row, resp):
    cfg = wa_cfg()
    if not cfg["enabled"] or row["risk_level"] != "High" or not str(row.get("customer_phone", "")).strip():
        return
    ok, info = send_meta(cfg, row["customer_phone"], "", row)
    resp["whatsapp"] = {"sent": ok, "detail": info, "mode": "dry-run" if cfg["dry_run"] else "live"}
    import csv, time
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "api_message_log.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "order_id", "phone", "mode", "ok", "detail"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), row["order_id"], row["customer_phone"], resp["whatsapp"]["mode"], ok, info])


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(405, {"error": "CORS is disabled; call this API from a trusted server"})

    def do_GET(self):
        if self.path == "/health":
            if not valid_api_key(self.headers.get("X-API-Key")):
                return self._send(401, {"error": "missing or invalid X-API-Key"})
            return self._send(200, {"status": "ok", "model": BUNDLE["best_model"], "policy": load_policy()})
        self._send(404, {"error": "use POST /score or GET /health"})

    def do_POST(self):
        if self.path != "/score":
            return self._send(404, {"error": "use POST /score"})
        if not valid_api_key(self.headers.get("X-API-Key")):
            return self._send(401, {"error": "missing or invalid X-API-Key"})
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            orders = data if isinstance(data, list) else [data]
            scored = score_orders(pd.DataFrame(orders), BUNDLE)
            pol = load_policy()
            res = []
            for _, r in scored.iterrows():
                resp = response_for(r, pol)
                auto_whatsapp(r, resp)
                res.append(resp)
            self._send(200, res if isinstance(data, list) else res[0])
        except Exception as e:
            self._send(400, {"error": str(e)})

    def log_message(self, *a):
        pass


def main(port=8000):
    global BUNDLE, API_KEY
    API_KEY = os.environ.get("RTO_API_KEY", "")
    if not API_KEY:
        raise RuntimeError("Set the RTO_API_KEY environment variable before starting the API")
    BUNDLE = load_bundle()
    print(f"RTO checkout API running on http://localhost:{port}  (POST /score, GET /health)  Ctrl+C to stop")
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8000)
