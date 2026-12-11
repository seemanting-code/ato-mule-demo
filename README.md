# ATO-to-Mule Withdrawal Detection

300,000 accounts, 1,000 account-takeover drains hidden inside. This scoring system held all 1,000 with zero innocent users blocked.

## What it does

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    A["Data<br/>300k accounts<br/>22.7k security events<br/>159k withdrawals"] --> B["Score<br/>4 behavioral signals"]
    B --> C{"Score"}
    C -->|"4"| D["Mule address<br/>24h hold + step-up"]
    C -->|"3"| E["Fresh one-off address<br/>24h hold + step-up"]
    C -->|"0-2"| F["No action"]
    D --> G["Mule network<br/>57 addresses, 400 drains<br/>monitor destinations"]
```

This project detects account-takeover-to-mule-withdrawal fraud in a synthetic crypto exchange dataset. It scores suspect withdrawals using behavioral signals; the evaluation uses a score of 3 or higher as the hold threshold.

**Implementation note:** The included scripts load the data, build the `scores` table, and print the score distribution. They do not connect to an exchange or place live account holds. The "held" result above describes the offline evaluation of the threshold.

## Example investigation

*Simulation — account U262063. No real account was put on hold.*

- **What caught my attention?** A 2FA reset and a new-device event from the Netherlands occurred two minutes apart, while the account country is GB.
- **Which records connect it to other activity, and why?** The account, security-event, and withdrawal records connect those events to U262063. Its $13,177.60 withdrawal was five days later; its destination appears only once, so these records don't connect it to other accounts at that address.
- **What should a human reviewer do next?** Verify whether the account holder recognises the reset and new device. The withdrawal five days later is a reason to review the timeline, not proof of takeover.
- **What can't the evidence tell you?** Whether the account holder was traveling or someone else controlled the device.

## The data

The synthetic dataset contains three tables covering October through December 2026:

| Table | Rows |
| --- | ---: |
| `accounts` | 300,000 |
| `security_events` | 22,703 |
| `withdrawals` | 159,459 |

The CSV data files are not in the repository. Run `gen_ato_mule.py` to regenerate them (seeded, a few seconds), then keep them gitignored in the local `data/` directory.

## The signals

Each suspect withdrawal is assessed using four behavioral signals:

1. A security change occurred within the previous hour.
2. The security event came from a country different from the account's country.
3. The destination address is new for that account.
4. The destination address has received withdrawals from three or more accounts.

A fifth signal, whether the withdrawal drains at least 90% of the account balance, needs a balance feed. Engineering has logged this as a request.

## Tested against hard negatives

A perfect score means nothing if the data only contains obvious fraud. The dataset plants decoys designed to look like ATO: 500 legit 2FA resets from the account's home country, 80 new-device events, and 200 large legit withdrawals to previously used addresses. It also includes a trap account, U262063: a foreign 2FA reset, a new device 2 minutes later, and a 13k withdrawal 5 days after. It looks like fraud but behaves like a customer, and the score keeps it below the alert threshold because the drain doesn't follow the security event within the hour. Every decoy scored below threshold. Zero false positives is the result of being tested against these, not an accident.

## Results

On this synthetic dataset, the evaluation caught exactly the 1,000 planted drains, with 100% precision and 100% recall. The planted fraud is 0.63% of all withdrawals (1,000 of 159,459).

Score distribution from score.py:

- **Score 4:** 400 accounts, drains to destinations in a mule network of 57 shared addresses.
- **Score 3:** 600 accounts, drains to fresh, one-off destination addresses.
- **Score 0-2:** everyone else, including every decoy.

Validation from evaluate.py against a held-out answer key: TP 1000, FP 0, FN 0 (precision, recall and F1 all 1.00).

## The mule network

The 1,000 drains split two ways: 600 to one-off destinations, 400 into just 57 known mule addresses. Each mule collects from 3 or more different accounts, up to 33 in the original dataset. No legitimate destination is shared by more than one account, so "3+ senders to one address" is a clean network signal on its own. This is the product insight: individual account monitoring misses the network. Destination-level monitoring catches the whole ring at once.

## Why threshold 3

Every alert is a 24-hour hold on someone's money, so the threshold is a business decision, not a math one. At 4, we would miss the 600 one-off drains entirely. At 2, the queue fills with partial patterns (a foreign login plus a normal withdrawal, a traveler with a new device), and each one is customer friction plus analyst time. At 3, every hold requires the full behavioral chain: security event, then a fast drain to a first-time destination. In production I'd track the review queue size and override rate weekly and move the threshold based on that, not on the model.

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

Use Python 3.11 or newer with DuckDB and pandas installed. From the project folder, run:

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
