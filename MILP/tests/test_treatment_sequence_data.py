"""Validate representative plant treatment sequence fixtures."""

import json
import unittest
from pathlib import Path


FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "plant_treatment_sequences.json"
)


class TestTreatmentSequenceData(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.plants = json.loads(
            FIXTURE_PATH.read_text(encoding="utf-8")
        )["plants"]

    def test_unique_plant_ids(self):
        """Each plant must have a unique identifier."""
        plant_ids = [plant["plant_id"] for plant in self.plants]
        self.assertEqual(len(plant_ids), len(set(plant_ids)))

    def test_process_identifiers(self):
        """Process identifiers must be present and unique per plant."""
        for plant in self.plants:
            with self.subTest(plant=plant["plant_id"]):
                process_ids = [
                    process["process_id"]
                    for process in plant["removal_processes"]
                ]
                self.assertTrue(all(process_ids))
                self.assertEqual(
                    len(process_ids), len(set(process_ids))
                )

    def test_process_order(self):
        """Processes must follow the expected plant-specific order."""
        for plant in self.plants:
            with self.subTest(plant=plant["plant_id"]):
                actual_order = [
                    process["process_id"]
                    for process in plant["removal_processes"]
                ]
                self.assertEqual(
                    actual_order, plant["expected_process_order"]
                )

    def test_treatment_completeness(self):
        """Each fixture must contain treatment processes and effects."""
        for plant in self.plants:
            with self.subTest(plant=plant["plant_id"]):
                self.assertTrue(plant["removal_processes"])

                for process in plant["removal_processes"]:
                    self.assertTrue(process["acts_on"])

                    for effect in process["acts_on"].values():
                        self.assertIn("max_removal_fraction", effect)
                        self.assertIn("unit_cost", effect)

    def test_removal_fraction_range(self):
        """Maximum removal fractions must be between zero and one."""
        for plant in self.plants:
            for process in plant["removal_processes"]:
                for effect in process["acts_on"].values():
                    fraction = effect["max_removal_fraction"]
                    self.assertGreaterEqual(fraction, 0)
                    self.assertLessEqual(fraction, 1)

    def test_non_negative_treatment_costs(self):
        """Treatment costs must not be negative."""
        for plant in self.plants:
            for process in plant["removal_processes"]:
                self.assertGreaterEqual(
                    process["fixed_cost_per_day"], 0
                )

                for effect in process["acts_on"].values():
                    self.assertGreaterEqual(effect["unit_cost"], 0)

    def test_synthetic_data_label(self):
        """Synthetic fixtures must be explicitly identified."""
        for plant in self.plants:
            self.assertEqual(plant["data_status"], "synthetic")

    def test_invalid_removal_fraction_is_detected(self):
        """A removal fraction above 100% must fail validation."""
        original_plants = self.plants

        try:
            self.plants = json.loads(json.dumps(original_plants))

            self.plants[0]["removal_processes"][0]["acts_on"][
                "turbidity"
            ]["max_removal_fraction"] = 1.5

            with self.assertRaises(AssertionError):
                self.test_removal_fraction_range()
        finally:
            self.plants = original_plants

if __name__ == "__main__":
    unittest.main()
