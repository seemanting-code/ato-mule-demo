# ATO-to-Mule Withdrawal Detection

300,000 accounts, 1,000 account-takeover drains hidden inside. This scoring system held all 1,000 with zero innocent users blocked.

## What it does

This project detects account-takeover-to-mule-withdrawal fraud in a synthetic crypto exchange dataset. It scores suspect withdrawals using behavioral signals; the evaluation uses a score of 3 or higher as the hold threshold.

**Implementation note:** The included scripts load the data, build the `scores` table, and print the score distribution. They do not connect to an exchange or place live account holds. The “held” result above describes the offline evaluation of the threshold.

## The data

The synthetic dataset contains three tables covering October through December 2026:

| Table | Rows |
| --- | ---: |
| `accounts` | 300,000 |
| `security_events` | 22,703 |
| `withdrawals` | 159,459 |

The CSV data files are not included in the repository. They are synthetic and available on request. Place the files in the local `data/` directory; keep them gitignored.

## The signals

Each suspect withdrawal is assessed using four behavioral signals:

1. A security change occurred within the previous hour.
2. The security event came from a country different from the account’s country.
3. The destination address is new for that account.
4. The destination address has received withdrawals from three or more accounts.

A fifth signal—whether the withdrawal drains at least 90% of the account balance—needs a balance feed. Engineering has logged this as a request.

## Results

On this synthetic dataset, the evaluation caught exactly the 1,000 planted drains, with 100% precision and 100% recall:

- **Score 4:** drains to destinations in a mule network of 57 shared addresses.
- **Score 3:** drains to fresh, one-off destination addresses.

## Honesty

Synthetic data means this scorecard is perfect by construction. In production, I would expect evasion. The [Known limitations](#known-limitations) section describes gaps and possible mitigations.

## Prevention

After any security event, first-time withdrawal destinations get a 24-hour hold plus step-up verification, and new devices trigger step-up verification. Attackers move on when cash-out slows down; real users barely notice.

## Known limitations

- **Slow drains:** The current one-hour window can miss activity spread over longer periods; widen it to seven days.
- **Aged devices:** Add a device-tenure signal to help identify older, previously trusted devices.
- **Partial drains:** Compare the withdrawal amount with the account balance; this needs the engineering balance-feed request.
- **Small mule networks:** Destinations used by only two senders do not meet the current three-account signal. Monitor the score-2 queue weekly and accept the associated precision cost if expanding coverage.
- **VPN to home country:** Country mismatch alone can miss this. Combine impossible-travel checks with device and IP signals.

## How to run

Use Python 3.11 or newer with DuckDB installed. From the project folder, run:

```text
python gen_ato_mule.py
python load_data.py
python score.py
python run_sql.py
python query.py
python evaluate.py
```

`gen_ato_mule.py` generates the synthetic dataset CSV files in the `data` folder.

`load_data.py` loads the three CSV files into `ato_mule.duckdb`. `score.py` builds or replaces the `scores` table and prints the score distribution.

`query.py` replays the full investigation step by step: exploring the data, stacking the signals one by one, building the scorecard, and mapping the mule network. Run it to watch the whole hunt unfold in your terminal.

`evaluate.py` grades the scorecard against the ground-truth answer key and prints true/false positives, false negatives, precision, recall and F1. On this synthetic dataset: 1000 true positives, 0 false positives, 0 false negatives. The answer key is not in the repo, available on request.

## Byline

Built by Karen See, Trust and Safety investigator, as a portfolio piece.
