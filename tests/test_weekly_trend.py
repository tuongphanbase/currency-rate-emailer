"""Run: python -m unittest discover tests

The weekly 7-day trend used to go out only from a run in the Monday
00:00-00:59 hour (Vietnam time). GitHub skips many scheduled runs (the
history shows 1-5 runs a day instead of 48), so on most Mondays no run landed
in that hour and the trend never went out. It now goes out with the first run
of the week, whatever hour that is, and only once.
"""
import csv
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

from test_settings import load


class WeeklyTrendSlot(unittest.TestCase):
    def setUp(self):
        self.m = load({"WATCHLIST": "USD,EUR"})
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.m.HISTORY_FILE = os.path.join(self.tmp.name, "rate_history.csv")
        self.m.WEEKLY_STATE_FILE = os.path.join(self.tmp.name, "weekly_trend_state.json")

    def at(self, *args):
        """Pretends the current Vietnam time is datetime(*args)."""
        when = datetime(*args, tzinfo=self.m.VN_TZ)
        patcher = mock.patch.object(self.m, "now_vn", return_value=when)
        patcher.start()
        self.addCleanup(patcher.stop)
        return when

    def write_history(self, now):
        with open(self.m.HISTORY_FILE, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["timestamp", "currency", "rate"])
            for days_ago, usd, eur in [(8, 26000.0, 28000.0), (3, 26100.0, 28100.0), (0, 26260.0, 27720.0)]:
                ts = (now - timedelta(days=days_ago, minutes=5)).strftime("%Y-%m-%d %H:%M")
                w.writerow([ts, "USD", usd])
                w.writerow([ts, "EUR", eur])

    def test_first_run_of_the_week_gets_the_trend_even_after_00xx(self):
        # Monday 2026-12-14 at 17:04: the hour this bot actually ran that day.
        now = self.at(2026, 12, 14, 17, 4)
        self.write_history(now)
        rows = self.m.weekly_trend_rows()
        self.assertIsNotNone(rows)
        by_code = {r["code"]: r for r in rows}
        self.assertAlmostEqual(by_code["USD"]["pct"], (26260 / 26000 - 1) * 100)
        self.assertEqual(by_code["EUR"]["arrow"], "GIẢM")

    def test_a_week_with_no_monday_run_still_gets_it(self):
        now = self.at(2026, 12, 16, 9, 30)  # Wednesday
        self.write_history(now)
        self.assertIsNotNone(self.m.weekly_trend_rows())

    def test_only_once_per_week(self):
        now = self.at(2026, 12, 14, 0, 36)
        self.write_history(now)
        self.assertIsNotNone(self.m.weekly_trend_rows())
        self.m.mark_weekly_trend_sent()
        with open(self.m.WEEKLY_STATE_FILE) as f:
            self.assertEqual(json.load(f), {"sent_week": "2026-W51"})
        self.assertIsNone(self.m.weekly_trend_rows())

    def test_opens_again_next_week(self):
        self.at(2026, 12, 21, 3, 55)
        with open(self.m.WEEKLY_STATE_FILE, "w") as f:
            json.dump({"sent_week": "2026-W51"}, f)
        self.assertTrue(self.m.weekly_slot_open())

    def test_unreadable_state_file_counts_as_not_sent(self):
        self.at(2026, 12, 21, 3, 55)
        with open(self.m.WEEKLY_STATE_FILE, "w") as f:
            f.write("not json")
        self.assertTrue(self.m.weekly_slot_open())


class GenerateMarksTheWeek(unittest.TestCase):
    """cmd_generate marks the week only when it builds a normal email."""

    def setUp(self):
        self.m = load({"WATCHLIST": "USD,EUR"})
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, cwd)
        when = datetime(2026, 12, 14, 17, 4, tzinfo=self.m.VN_TZ)
        for name, value in [
            ("now_vn", lambda: when),
            ("fetch_market_rates", lambda: {"USD": 26260.0, "EUR": 27720.0}),
            ("fetch_vcb_rates", lambda: {}),
            ("fetch_fawaz_rates", lambda: {}),
            ("fetch_fxrates_rates", lambda: {}),
            ("fetch_coingecko_rates", lambda: {}),
        ]:
            patcher = mock.patch.object(self.m, name, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_normal_run_marks_the_week(self):
        self.m.cmd_generate()
        with open(self.m.WEEKLY_STATE_FILE) as f:
            self.assertEqual(json.load(f), {"sent_week": "2026-W51"})
        self.assertFalse(self.m.weekly_slot_open())

    def test_skipped_run_leaves_the_week_open(self):
        with open(self.m.STATE_FILE, "w") as f:
            json.dump({"USD": 26260.0, "EUR": 27720.0}, f)
        with mock.patch.object(self.m, "ALERT_THRESHOLD_PERCENT", 0.5):
            self.m.cmd_generate()
        self.assertFalse(os.path.exists(self.m.WEEKLY_STATE_FILE))
        self.assertTrue(self.m.weekly_slot_open())


class VcbComparable(unittest.TestCase):
    def setUp(self):
        self.m = load({"WATCHLIST": "USD,KRW"})

    def test_a_blank_side_is_left_out_of_the_average(self):
        # fetch_vcb_rates() stores 0.0 for a side VCB shows as "-".
        vcb = {"USD": {"buy": 26000.0, "sell": 26400.0}, "KRW": {"buy": 0.0, "sell": 19.5}}
        comparable = self.m.collect_comparable_rates({}, vcb, {}, {}, {})
        name = self.m.SOURCES[1][0]
        self.assertEqual(comparable["USD"][name], 26200.0)
        self.assertEqual(comparable["KRW"][name], 19.5)


if __name__ == "__main__":
    unittest.main()
