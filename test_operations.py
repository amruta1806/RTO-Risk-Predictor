import os
import tempfile
import unittest

import pandas as pd

from src.operations import (
    append_audit,
    append_pilot_orders,
    drift_summary,
    fairness_summary,
    load_benchmarks,
    pilot_metrics,
    update_pilot_outcomes,
)


class OperationsTests(unittest.TestCase):
    def test_benchmarks_validate_and_average_duplicate_pincodes(self):
        result = load_benchmarks(pd.DataFrame({
            "pincode": ["012345", "012345", "543210"],
            "rto_rate": [0.2, 0.4, 0.1],
        }))
        self.assertAlmostEqual(result["012345"], 0.3)
        self.assertAlmostEqual(result["543210"], 0.1)
        with self.assertRaises(ValueError):
            load_benchmarks(pd.DataFrame({"pincode": ["123456"], "rto_rate": [1.2]}))

    def test_pilot_assignments_persist_and_only_add_new_orders(self):
        scored = pd.DataFrame([{
            "order_id": "A1", "rto_probability": 0.7, "payment_mode": "COD",
            "order_value": 1200, "pincode": "012345", "best_action": "Verify",
        }])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "pilot.csv")
            first, added = append_pilot_orders(scored, path, "seller")
            second, added_again = append_pilot_orders(scored, path, "seller")
        self.assertEqual(added, 1)
        self.assertEqual(added_again, 0)
        self.assertEqual(first.loc[0, "group"], second.loc[0, "group"])

    def test_feedback_updates_only_assigned_ids_and_validates_input(self):
        pilot = pd.DataFrame([{
            "order_id": "A1", "group": "Intervention", "risk": 0.6,
            "action_applied": "", "actual_rto": "",
        }])
        feedback = pd.DataFrame([{"order_id": "A1", "is_rto": 1, "action_applied": "yes"}])
        result = update_pilot_outcomes(pilot, feedback)
        self.assertEqual(int(result.loc[0, "actual_rto"]), 1)
        self.assertEqual(int(result.loc[0, "action_applied"]), 1)
        with self.assertRaisesRegex(ValueError, "not found"):
            update_pilot_outcomes(pilot, pd.DataFrame([{"order_id": "missing", "is_rto": 0}]))
        with self.assertRaises(ValueError):
            update_pilot_outcomes(pilot, pd.DataFrame([{"order_id": "A1", "is_rto": 2}]))

    def test_feedback_updates_csv_columns_inferred_as_floats(self):
        pilot = pd.DataFrame({
            "order_id": ["A1", "A2"],
            "actual_rto": [float("nan"), float("nan")],
            "action_applied": [float("nan"), float("nan")],
        })
        outcomes = pd.DataFrame([
            {"order_id": "A1", "is_rto": 1, "action_applied": "yes"},
            {"order_id": "A2", "is_rto": 0, "action_applied": "no"},
        ])
        result = update_pilot_outcomes(pilot, outcomes)
        self.assertEqual(result["actual_rto"].tolist(), [1, 0])
        self.assertEqual(result["action_applied"].tolist(), [1, 0])

    def test_feedback_updates_pilot_round_tripped_through_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "pilot.csv")
            pd.DataFrame({
                "order_id": ["A1"],
                "actual_rto": [""],
                "action_applied": [""],
            }).to_csv(path, index=False)
            pilot = pd.read_csv(path, dtype={"order_id": str})
        feedback = pd.DataFrame([{"order_id": "A1", "is_rto": 1, "action_applied": "yes"}])
        result = update_pilot_outcomes(pilot, feedback)
        self.assertEqual(int(result.loc[0, "actual_rto"]), 1)
        self.assertEqual(int(result.loc[0, "action_applied"]), 1)

    def test_pilot_metrics_fairness_and_calibration_summary(self):
        pilot = pd.DataFrame([
            {"group": "Control", "actual_rto": 1, "action_applied": "", "risk": 0.4},
            {"group": "Control", "actual_rto": 0, "action_applied": "", "risk": 0.4},
            {"group": "Intervention", "actual_rto": 0, "action_applied": 1, "risk": 0.4},
            {"group": "Intervention", "actual_rto": 0, "action_applied": 0, "risk": 0.4},
        ])
        metrics = pilot_metrics(pilot)
        self.assertEqual(metrics["control"]["rto_rate"], 0.5)
        self.assertEqual(metrics["intervention"]["action_applied_rate"], 0.5)
        self.assertAlmostEqual(drift_summary(pilot, min_orders=4)["gap"], -0.15)
        scored = pd.DataFrame([
            {"order_id": str(i), "city_tier": "Tier 1", "risk_level": "High",
             "rto_probability": 0.7}
            for i in range(3)
        ])
        self.assertTrue(fairness_summary(scored, "city_tier", min_orders=2).iloc[0]["orders"] == 3)

    def test_audit_appends_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "audit.csv")
            append_audit(path, "A1", "Call", 0.7, "Queued")
            append_audit(path, "A2", "WhatsApp", 0.4, "Dry run")
            append_audit(path, "BATCH", "Pilot assignment", None, "Assigned")
            audit = pd.read_csv(path)
        self.assertEqual(audit["order_id"].tolist(), ["A1", "A2", "BATCH"])
        self.assertTrue(pd.isna(audit.loc[2, "risk"]))


if __name__ == "__main__":
    unittest.main()
