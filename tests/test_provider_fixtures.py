import json
import unittest
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "packages" / "contracts" / "twogis"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class TwoGisFixturesTest(unittest.TestCase):
    def test_mock_pages_have_distinct_branch_ids_and_a_consistent_total(self):
        pages = [
            load(f"places-page-{number}.json")
            for number in (1, 2)
        ]
        items = []
        for page in pages:
            self.assertEqual(page["meta"]["code"], 200)
            self.assertEqual(page["result"]["total"], 2)
            self.assertEqual(len(page["result"]["items"]), 1)
            items.extend(page["result"]["items"])

        self.assertEqual(len({item["id"] for item in items}), len(items))
        for item in items:
            self.assertIsInstance(item["id"], str)
            self.assertEqual(item["type"], "branch")
            self.assertTrue(item["name"].startswith("Синтетическая "))
            self.assertTrue(-90 <= item["point"]["lat"] <= 90)
            self.assertTrue(-180 <= item["point"]["lon"] <= 180)
        self.assertNotIn("contact_groups", items[0])
        self.assertEqual(items[1]["contact_groups"][0]["contacts"][0]["type"], "phone")

    def test_nested_rubric_matches_branch_and_keeps_region_scope(self):
        group = load("rubrics.json")["result"]["items"][0]
        rubric = group["rubrics"][0]
        item = load("places-page-1.json")["result"]["items"][0]
        self.assertEqual(rubric["parent_id"], group["id"])
        self.assertEqual(rubric["region_id"], group["region_id"])
        self.assertEqual(rubric["id"], item["rubrics"][0]["id"])

    def test_empty_result_can_be_reported_in_the_envelope(self):
        payload = load("no-results.json")
        self.assertEqual(payload["meta"]["code"], 404)
        self.assertEqual(payload["meta"]["error"]["type"], "itemNotFound")
        self.assertNotIn("result", payload)
