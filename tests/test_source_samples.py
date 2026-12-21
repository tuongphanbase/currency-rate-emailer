"""Run: python -m unittest discover tests

Each rate source, read from a saved copy of its real answer
(tests/fixtures/sources/). See tests/source_samples.py.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_samples  # noqa: E402
from test_settings import load  # noqa: E402

emailer = load()

# Name -> what to fetch. tools/capture_sources.py runs these live.
CHECKS = {
    "Market rates (open.er-api.com)": lambda m: m.fetch_market_rates(),
    "Vietcombank XML": lambda m: m.fetch_vcb_rates(),
    "fawazahmed0 currency-api": lambda m: m.fetch_fawaz_rates(),
    "fxratesapi.com": lambda m: m.fetch_fxrates_rates(),
    "CoinGecko": lambda m: m.fetch_coingecko_rates(),
}

# VND per US dollar has stayed well inside this band for years.
USD_LOW, USD_HIGH = 20_000, 40_000


class SavedSources(source_samples.SampleTestCase):
    module = emailer
    checks = CHECKS

    def assert_mid_rates(self, rates):
        self.assertGreaterEqual(len(rates), len(emailer.WATCHLIST) - 3, sorted(rates))
        self.assertTrue(USD_LOW < rates["USD"] < USD_HIGH, rates["USD"])
        for code, value in rates.items():
            self.assertGreater(value, 0, code)
        if "EUR" in rates:
            self.assertTrue(0.7 < rates["EUR"] / rates["USD"] < 1.6, rates["EUR"])
        if "JPY" in rates:
            self.assertTrue(rates["JPY"] < rates["USD"] / 50, rates["JPY"])

    def test_market(self):
        self.assert_mid_rates(self.run_check("Market rates (open.er-api.com)"))

    def test_fawaz(self):
        self.assert_mid_rates(self.run_check("fawazahmed0 currency-api"))

    def test_fxrates(self):
        self.assert_mid_rates(self.run_check("fxratesapi.com"))

    def test_coingecko(self):
        self.assert_mid_rates(self.run_check("CoinGecko"))

    def test_vietcombank(self):
        rates = self.run_check("Vietcombank XML")
        self.assertGreaterEqual(len(rates), 8, sorted(rates))
        usd = rates["USD"]
        self.assertTrue(USD_LOW < usd["buy"] < USD_HIGH, usd)
        self.assertTrue(usd["buy"] <= usd["sell"] < USD_HIGH, usd)


if __name__ == "__main__":
    unittest.main()
