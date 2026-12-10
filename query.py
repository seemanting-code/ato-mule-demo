from pathlib import Path

import duckdb

from score import SCORES_SQL


DATABASE_PATH = Path(__file__).resolve().parent / "ato_mule.duckdb"

QUERY_STEPS = [
    (
        "date range of withdrawals",
        """
        SELECT MIN(time) AS first_withdrawal, MAX(time) AS last_withdrawal
        FROM withdrawals;
        """,
    ),
    (
        "security event counts by type",
        """
        SELECT event_type, COUNT(*) AS how_many
        FROM security_events
        GROUP BY event_type
        ORDER BY how_many DESC;
        """,
    ),
    (
        "unique withdrawal destinations",
        """
        SELECT COUNT(DISTINCT destination_address) AS unique_destinations
        FROM withdrawals;
        """,
    ),
    (
        "accounts with a withdrawal within one hour of a security event",
        """
        SELECT COUNT(DISTINCT s.account_id) AS unique_accounts
        FROM security_events s
        JOIN withdrawals w ON s.account_id = w.account_id
        WHERE w.time > s.time
          AND w.time <= s.time + INTERVAL '1 hour';
        """,
    ),
    (
        "foreign-country accounts with a withdrawal within one hour",
        """
        SELECT COUNT(DISTINCT s.account_id) AS foreign_country_accounts
        FROM security_events s
        JOIN withdrawals w ON s.account_id = w.account_id
          AND w.time > s.time
          AND w.time <= s.time + INTERVAL '1 hour'
        JOIN accounts a ON a.account_id = s.account_id
        WHERE s.ip_country <> a.country;
        """,
    ),
    (
        "accounts routing to mule destinations within one hour",
        """
        SELECT COUNT(DISTINCT s.account_id) AS mule_routed_accounts
        FROM security_events s
        JOIN withdrawals w ON s.account_id = w.account_id
          AND w.time > s.time
          AND w.time <= s.time + INTERVAL '1 hour'
        WHERE w.destination_address IN (
          SELECT destination_address
          FROM withdrawals
          GROUP BY destination_address
          HAVING COUNT(DISTINCT account_id) >= 3
        );
        """,
    ),
    (
        "score distribution",
        """
        SELECT sig_security_1h + sig_foreign_country + sig_first_time_dest + sig_mule_dest AS score,
               COUNT(*) AS accounts
        FROM scores
        GROUP BY score
        ORDER BY score DESC;
        """,
    ),
    (
        "the scorecard, one row per suspect account",
        """
        SELECT account_id, destination_address, amount_usd, sig_security_1h, sig_foreign_country, sig_first_time_dest, sig_mule_dest,
               sig_security_1h + sig_foreign_country + sig_first_time_dest + sig_mule_dest AS score
        FROM scores
        ORDER BY score DESC, amount_usd DESC;
        """,
    ),
    (
        "withdrawal totals by mule destination",
        """
        SELECT destination_address,
               COUNT(DISTINCT account_id) AS drained_accounts,
               SUM(amount_usd) AS total_usd
        FROM scores
        WHERE sig_mule_dest = 1
        GROUP BY destination_address
        ORDER BY total_usd DESC;
        """,
    ),
    (
        "total value routed to mule destinations",
        """
        SELECT SUM(amount_usd) AS mule_total_usd
        FROM scores
        WHERE sig_mule_dest = 1;
        """,
    ),
]


def main() -> None:
    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        connection.execute(SCORES_SQL)

        for step_number, (title, query) in enumerate(QUERY_STEPS, start=1):
            print(f"\n=== Step {step_number}: {title} ===")
            result = connection.execute(query)
            print("\t".join(column[0] for column in result.description))
            for row in result.fetchall():
                print("\t".join(str(value) for value in row))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
