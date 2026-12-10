# ATO-to-Mule Withdrawal Detection

300,000 accounts, 1,000 account-takeover drains hidden inside. This scoring system held all 1,000 with zero innocent users blocked.

## What it does

This project detects account-takeover-to-mule-withdrawal fraud in a synthetic crypto exchange dataset. It scores suspect withdrawals using behavioral signals; the evaluation uses a score of 3 or higher as the hold threshold.

**Implementation note:** The included scripts load the data, build the `scores` table, and print the score distribution. They do not connect to an exchange or place live account holds. The "held" result above describes the offline evaluation of the threshold.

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

The 1,000 drains split two ways: 600 to one-off destinations, 400 into just 57 known mule addresses. Each mule collects from 3 to 33 different accounts in the same window. No legitimate destination is shared by more than one account, so "3+ senders to one address" is a clean network signal on its own. This is the product insight: individual account monitoring misses the network. Destination-level monitoring catches the whole ring at once.

## Why threshold 3

Every alert is a 24-hour hold on someone's money, so the threshold is a business decision, not a math one. At 4, we would miss the 600 one-off drains entirely. At 2, the queue fills with partial patterns (a foreign login plus a normal withdrawal, a traveler with a new device), and each one is customer friction plus analyst time. At 3, every hold requires the full behavioral chain: security event, then a fast drain to a first-time destination. In production I'd track the review queue size and override rate weekly and move the threshold based on that, not on the model.

## Honesty