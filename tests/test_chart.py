"""The 90-day chart: read from rate_history.csv and attached to the email."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import currency_rate_emailer as bot  # noqa: E402


class ChartTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        old = os.getcwd()
        os.chdir(self.dir.name)
        self.addCleanup(os.chdir, old)

    def history(self, *rows):
        with open(bot.HISTORY_FILE, "w") as f:
            f.write("timestamp,currency,rate\n")
            for days_ago, code, rate in rows:
                f.write(f"{bot.now_vn() - timedelta(days=days_ago):%Y-%m-%d %H:%M},{code},{rate}\n")

    def test_uses_history_and_this_run(self):
        self.history((200, "USD", 1), (10, "USD", 25000), (5, "USD", 25500), (5, "XXX", 9), (5, "JPY", "bad"))
        chart = bot.history_chart({"USD": 26000.0, "JPY": 161.2})
        self.assertEqual(len(chart["text"]), 1)  # JPY has only today's value
        self.assertIn("26.000 đ, ▲ +4,0%", chart["text"][0])

    def test_few_rows_and_the_rest_in_words(self):
        codes = bot.WATCHLIST[:9]
        self.history(*[(10, code, 1000) for code in codes])
        # The first four stay, then the two that moved the most: codes 8 and 7.
        chart = bot.history_chart({code: 1000 + n * 10 for n, code in enumerate(codes)})
        shown = [line[2:].split(" ")[0] for line in chart["text"][:-1]]
        self.assertEqual(shown, codes[:4] + [codes[8], codes[7]])
        self.assertTrue(chart["text"][-1].startswith("Các loại khác, trong 90 ngày: "))
        for code in codes[4:7]:
            self.assertIn(code, chart["text"][-1])
        self.assertIn("Các loại khác", chart["html"])

    def test_no_history(self):
        chart = bot.history_chart({"USD": 26000.0})
        self.assertIsNone(chart["png"])
        self.assertIn("Chưa đủ lịch sử", chart["html"])

    def run_bot(self):
        def fail():
            raise RuntimeError("off")
        out = contextlib.redirect_stdout(io.StringIO())
        with out, mock.patch.object(bot, "fetch_market_rates", return_value={"USD": 26000.0}), \
                mock.patch.object(bot, "fetch_vcb_rates", fail), mock.patch.object(bot, "fetch_fawaz_rates", fail), \
                mock.patch.object(bot, "fetch_fxrates_rates", fail), \
                mock.patch.object(bot, "fetch_coingecko_rates", fail):
            bot.cmd_generate()

    def test_email_carries_the_image_and_no_svg(self):
        self.history((10, "USD", 25000), (8, "USD", 25100))
        self.run_bot()
        with open(bot.EMAIL_HTML_FILE) as f:
            html = f.read()
        self.assertNotIn("<svg", html)
        self.assertIn("cid:ratechart", html)
        with mock.patch.multiple(bot, GMAIL_ADDRESS="a@example.com", GMAIL_APP_PASSWORD="x",
                                 CURRENCY_RECIPIENT="b@example.com"), \
                mock.patch.object(bot.botkit, "send_email") as send, contextlib.redirect_stdout(io.StringIO()):
            bot.cmd_send()
        images = [p for p in send.call_args[0][0].walk() if p.get_content_type() == "image/png"]
        self.assertEqual([p["Content-ID"] for p in images], ["<ratechart>"])

    def test_old_chart_is_not_reused(self):
        with open(bot.CHART_FILE, "wb") as f:
            f.write(b"old")
        self.run_bot()  # no history: no chart this time
        self.assertFalse(os.path.exists(bot.CHART_FILE))


if __name__ == "__main__":
    unittest.main()
