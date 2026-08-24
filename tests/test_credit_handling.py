import sys
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.search import SearchEngine, CreditExhaustedException, MaxQueriesReachedException


class TestCreditHandling(unittest.TestCase):
    def test_serper_429_quota_exhausted(self):
        engine = SearchEngine(provider="serper", api_key="dummy_test_key")

        # Mock requests.post returning HTTP 429 (Rate Limit / Quota Exhausted)
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.text = '{"message": "Not enough credits"}'

        with patch("requests.post", return_value=mock_response):
            with self.assertRaises(CreditExhaustedException):
                engine.query("Test Pharmacy London Aesthetics")

        # Assert credit guard is flagged
        assert engine.credits_exhausted is True
        print("[PASS] test_serper_429_quota_exhausted: CreditExhaustedException raised & guard set")

    def test_max_queries_budget_enforcement(self):
        engine = SearchEngine(provider="ddgs", max_queries=2)

        with patch.object(engine, "_query_ddgs", return_value=[{"title": "Test", "snippet": "", "link": ""}]):
            # Query 1 (Allowed)
            res1 = engine.query("Pharmacy 1 SW1A1AA")
            assert len(res1) == 1

            # Query 2 (Allowed)
            res2 = engine.query("Pharmacy 2 M11AA")
            assert len(res2) == 1

            # Query 3 (Should raise MaxQueriesReachedException)
            with self.assertRaises(MaxQueriesReachedException):
                engine.query("Pharmacy 3 LS12AB")

        print("[PASS] test_max_queries_budget_enforcement: Cleanly halted at query limit")


if __name__ == "__main__":
    print("\n--- Running Credit Guard & Budget Tests ---")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestCreditHandling)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if result.wasSuccessful():
        print("--- All Credit Guard Tests Passed! ---\n")
    else:
        sys.exit(1)
