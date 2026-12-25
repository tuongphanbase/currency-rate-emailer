# Currency Rate Emailer

Live page: https://tuongphanbase.github.io/currency-rate-emailer/

Emails a summary of exchange rates for a watchlist of currencies -> VND,
compared across five independent sources (market mid-rate, Vietcombank,
fawazahmed0/currency-api, fxratesapi.com, and CoinGecko via USDT).

The email includes a best-rate highlight, a cross-source discrepancy alert, a
side-by-side comparison table, quick VND conversions, a chart of the
last 90 days (the first four currencies and the two others that moved the most;
the rest in one line of words), and a weekly 7-day trend. See the docstring at the top of `currency_rate_emailer.py` for the full
details.

`email_preview.html` shows what the email looks like.

## Setup

1. Add these secrets under Settings -> Secrets and variables -> Actions:
   - `GMAIL_ADDRESS`: your Gmail address
   - `GMAIL_APP_PASSWORD`: a Gmail App Password (https://myaccount.google.com/apppasswords)
   - `CURRENCY_RECIPIENT`: where to send the email
2. Optional: add **Variables** (same page, Variables tab) to change the
   defaults: `WATCHLIST`, `ALERT_THRESHOLD_PERCENT` (only email when a rate
   moved at least this much; unset = every run), `DISCREPANCY_THRESHOLD_PERCENT`,
   `CONVERT_AMOUNTS_VND`.
3. Test it: Actions tab -> "Send Currency Rate Summary" -> Run workflow.

It runs every 30 minutes (`.github/workflows/send-currency-rate.yml`) and
commits `last_rates.json`, `rate_history.csv` and `weekly_trend_state.json`
back to the repo after each run; the history feeds the weekly trend sent with
the first run from Monday 00:00 on (Vietnam time) and the 90-day chart in
every email. The chart is an inline PNG drawn by `botchart.py` (shared with the
other bots, original in `emailer-dashboard`): Gmail removes inline SVG, so the
sparklines the weekly table used to have never showed there.

The workflow and `requirements.txt` were rebuilt after the original repo was
lost; the script itself is the original.

## Running it locally

```
pip install requests
export GMAIL_ADDRESS="you@gmail.com"
export GMAIL_APP_PASSWORD="16-char-app-password"
export CURRENCY_RECIPIENT="where-to-send@example.com"
python currency_rate_emailer.py generate   # fetch rates, build the email
python currency_rate_emailer.py send       # send it via Gmail
```

Optional settings: `WATCHLIST`, `CONVERT_AMOUNTS_VND`,
`ALERT_THRESHOLD_PERCENT`, `DISCREPANCY_THRESHOLD_PERCENT`.

## Saved source pages

`tests/fixtures/sources/` holds saved copies of the real pages the bot reads, and `tests/test_source_samples.py` checks the bot still reads them, offline, on every push. The **Check sources** workflow fetches fresh copies every day (no email, no secrets) and turns red when a site changes its layout, before the bot sends a wrong or empty email. Run it by hand with **save** ticked to replace the saved copies; `python tools/capture_sources.py` does the same locally.
