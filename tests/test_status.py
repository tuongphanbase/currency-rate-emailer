import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import currency_rate_emailer as bot  # noqa: E402


def fail(*_a, **_k):
    raise RuntimeError("down")


class StatusTest(unittest.TestCase):
    def run_generate(self, **fetchers):
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            os.chdir(tmp)
            try:
                out = io.StringIO()
                patches = [mock.patch.object(bot, name, f) for name, f in fetchers.items()]
                with contextlib.ExitStack() as stack:
                    for p in patches:
                        stack.enter_context(p)
                    stack.enter_context(mock.patch.object(bot, "load_previous_rates", return_value={}))
                    stack.enter_context(mock.patch.object(bot, "save_rates"))
                    stack.enter_context(mock.patch.object(bot, "append_history"))
                    stack.enter_context(contextlib.redirect_stdout(out))
                    bot.cmd_generate()
                return out.getvalue()
            finally:
                os.chdir(cwd)

    def test_all_sources_down_is_an_error(self):
        out = self.run_generate(fetch_market_rates=fail, fetch_vcb_rates=fail, fetch_fawaz_rates=fail,
                                fetch_fxrates_rates=fail, fetch_coingecko_rates=fail)
        self.assertIn("::error title=bot-status::", out)

    def test_small_move_sends_nothing_but_keeps_history(self):
        rates = {"USD": 26000.0, "EUR": 28000.0}
        history = []
        with mock.patch.object(bot, "ALERT_THRESHOLD_PERCENT", 1.0), \
                mock.patch.object(bot, "append_history", side_effect=history.append):
            cwd = os.getcwd()
            with tempfile.TemporaryDirectory() as tmp:
                os.chdir(tmp)
                try:
                    with mock.patch.object(bot, "fetch_market_rates", return_value=rates), \
                            mock.patch.object(bot, "load_previous_rates", return_value={"USD": 25900.0, "EUR": 28100.0}), \
                            mock.patch.object(bot, "save_rates") as save, \
                            contextlib.redirect_stdout(io.StringIO()):
                        bot.cmd_generate()
                    with open(bot.EMAIL_BODY_FILE) as f:
                        self.assertEqual(f.read(), "")
                finally:
                    os.chdir(cwd)
        save.assert_not_called()
        self.assertEqual(history, [rates])

    def test_workflow_threshold_defaults_to_one_percent(self):
        root = os.path.join(os.path.dirname(__file__), "..")
        with open(os.path.join(root, ".github", "workflows", "send-currency-rate.yml"), encoding="utf-8") as f:
            self.assertIn("vars.ALERT_THRESHOLD_PERCENT || '1'", f.read())

    def test_annotation_escapes_newlines(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bot.report_status("error", "a\nb 5%")
        self.assertEqual(out.getvalue(), "::error title=bot-status::a b 5%25\n")


if __name__ == "__main__":
    unittest.main()
