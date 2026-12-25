# AI-Based RTO Risk Predictor

A Streamlit prototype for exploring return-to-origin (RTO) risk in ecommerce orders.
It is a demo, not a production-ready seller integration: the included order dataset is
synthetic, and its risk and savings figures are estimates.

## Features in this project

- Seller dashboard with order risk, RTO trends, product and pincode breakdowns, and reports.
- Per-order Low/Medium/High risk scores, explanations, and suggested interventions.
- COD Gatekeeper with configurable prepaid/partial-advance thresholds and checkout simulator.
- Manual review queue for high-risk orders when the action is enabled in Settings.
- WhatsApp Cloud API configuration with dry-run enabled by default, plus simulated customer replies.
- Built-in Seller Copilot answers using local order analytics; no external AI key required.
- Local checkout scoring API protected by an `X-API-Key`.
- CSV import helpers for standard, Shopify, and WooCommerce exports.
- Optional seller-uploaded pincode benchmark rates used as a scoring feature. Upload a CSV with
  `pincode,rto_rate` columns; rates must be fractions from 0 to 1 (for example, `0.24` = 24%).
- Pilot comparison that persistently assigns new orders to control/intervention groups, accepts
  verified `order_id,is_rto` outcomes, and reports observed group rates. It is an observational
  summary, not proof that an intervention caused a change.
- A location-proxy review comparing predicted risk and high-risk flag rates by city tier or
  pincode. This is not a protected-class fairness audit or fairness certification.
- A labeled-outcome calibration-gap monitor and gated retraining from an authorized CSV with
  `is_rto` labels. Retraining requires 100+ rows and at least five examples per class.
- Seller-local action audit trail for recorded messages, manual-review actions, simulated replies,
  pilot assignments, and labeled outcomes.

Important limits: pincode benchmarks are seller-supplied and are not independently verified.
The calibration-gap check is not full feature-drift detection. Retraining replaces the model and
evaluation outputs shared by the local project installation; back them up first. Manual review
does not stop fulfillment in an external store. There is no direct Shopify/WooCommerce checkout
installation, public webhook, or automated phone-call service. Model performance and savings are
not validated on real seller data.

## First-time setup (PowerShell)

From the extracted `rto_risk_predictor` folder:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src\train_model.py
python -m streamlit run app.py
```

Open the Streamlit URL it prints (normally `http://localhost:8501`). Demo login:
`demo@rto.com` / `demo123`.

For later runs, activate the existing environment and start Streamlit:

```powershell
.\venv\Scripts\Activate.ps1
python -m streamlit run app.py
```

## Checkout API (optional, local development)

In another PowerShell terminal, from the project folder:

```powershell
.\venv\Scripts\Activate.ps1
$env:RTO_API_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
python src\api.py
```

Keep the key private. Send it as the `X-API-Key` header from a trusted server, never
from browser code, a Shopify theme, or a public client. Example request in another
terminal, with the key entered locally:

```powershell
$headers = @{ "X-API-Key" = "YOUR_LOCAL_API_KEY" }
$order = @{
  order_id = "TEST-001"
  payment_mode = "COD"
  order_value = 3500
  pincode = "800001"
  city_tier = "Tier 3"
  previous_rto_count = 1
  address_quality_score = 0.5
  product_category = "Fashion"
} | ConvertTo-Json
Invoke-RestMethod -Uri "http://localhost:8000/score" -Method Post `
  -ContentType "application/json" -Headers $headers -Body $order
```

The API returns machine-readable JSON for a store backend to interpret. It does not
install an integration into a store. Do not expose this development server publicly
without a production deployment, HTTPS, and additional operational security controls.

## WhatsApp

The UI's reply simulation is for demonstration only. Live message sending requires
valid Meta credentials, a configured sender, approved templates as applicable, and
eligible recipient numbers. Keep **Dry run** enabled unless you intentionally test
live delivery with a permitted recipient. Real inbound reply webhooks are not included.

## Tests

```powershell
python test_app.py
python -m unittest test_copilot.py
python -m unittest test_operations.py
```
