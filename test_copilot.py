import os
import sys
import unittest

import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "src"))
from copilot import answer_rules


def sample_orders():
    return pd.DataFrame([
        {"order_id": f"ORD{i}", "pincode": "400001", "risk_level": "High",
         "rto_probability": 0.7, "payment_mode": "COD", "order_value": 1500,
         "reasons": "COD payment (+20 pts)", "best_action": "Verify address",
         "risk_after": 0.5, "courier_partner": "Courier A", "city_tier": "Tier 2",
         "product_category": "Fashion"}
        for i in range(5)
    ] + [
        {"order_id": "ORD9", "pincode": "500001", "risk_level": "Low",
         "rto_probability": 0.1, "payment_mode": "Prepaid", "order_value": 900,
         "reasons": "No strong risk drivers", "best_action": "Ship normally",
         "risk_after": 0.1, "courier_partner": "Courier B", "city_tier": "Tier 1",
         "product_category": "Books"}
    ])


class CopilotTests(unittest.TestCase):
    def test_answers_order_lookup_from_local_data(self):
        answer = answer_rules("Why is ORD0 risky?", sample_orders(), 200)
        self.assertIn("ORD0", answer)
        self.assertIn("70%", answer)
        self.assertIn("Verify address", answer)

    def test_pincode_answer_uses_sample_threshold_and_non_blocking_language(self):
        answer = answer_rules("Which pincodes should I avoid?", sample_orders(), 200)
        self.assertIn("400001", answer)
        self.assertIn("5 orders", answer)
        self.assertIn("rather than block", answer)

    def test_payment_answer_handles_zero_prepaid_risk(self):
        data = sample_orders()
        data.loc[data.payment_mode == "Prepaid", "rto_probability"] = 0
        answer = answer_rules("COD vs prepaid?", data, 200)
        self.assertIn("higher", answer)
        self.assertNotIn("inf", answer.lower())

    def test_review_question_returns_high_risk_orders_and_actions(self):
        answer = answer_rules("Which orders should I review?", sample_orders(), 200)
        self.assertIn("ORD0", answer)
        self.assertIn("Verify address", answer)

    def test_trend_question_reports_monthly_data(self):
        data = sample_orders()
        data["order_date"] = ["2026-01-03"] * len(data)
        answer = answer_rules("Show monthly RTO trend", data, 200)
        self.assertIn("2026-01", answer)
        self.assertIn("predicted RTO", answer)

if __name__ == "__main__":
    unittest.main()
