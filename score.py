from pathlib import Path

import duckdb


DATABASE_PATH = Path(__file__).resolve().parent / "ato_mule.duckdb"

SCORES_SQL = """
CREATE OR REPLACE TABLE scores AS
WITH suspects AS (
  SELECT DISTINCT s.account_id, w.destination_address, w.amount_usd, w.time AS withdrawal_time
  FROM security_events s
  JOIN withdrawals w ON s.account_id = w.account_id
    AND w.time > s.time
    AND w.time <= s.time + INTERVAL '1 hour'
  JOIN accounts a ON a.account_id = s.account_id
  WHERE s.ip_country <> a.country
)
SELECT
  sp.account_id,
  sp.destination_address,
  sp.amount_usd,
  sp.withdrawal_time,
  1 AS sig_security_1h,
  1 AS sig_foreign_country,
  CASE WHEN NOT EXISTS (
    SELECT 1 FROM withdrawals p
    WHERE p.account_id = sp.account_id
      AND p.destination_address = sp.destination_address
      AND p.time < sp.withdrawal_time
  ) THEN 1 ELSE 0 END AS sig_first_time_dest,
  CASE WHEN (
    SELECT COUNT(DISTINCT w2.account_id)
    FROM withdrawals w2
    WHERE w2.destination_address = sp.destination_address
  ) >= 3 THEN 1 ELSE 0 END AS sig_mule_dest
FROM suspects sp;
"""

DISTRIBUTION_SQL = """
WITH account_scores AS (
  SELECT
    account_id,
    MAX(sig_security_1h + sig_foreign_country + sig_first_time_dest + sig_mule_dest) AS score
  FROM scores
  GROUP BY account_id
)
SELECT score, COUNT(*) AS account_count
FROM account_scores
GROUP BY score
ORDER BY score DESC;
"""


def main() -> None:
    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        connection.execute(SCORES_SQL)
        distribution = connection.execute(DISTRIBUTION_SQL).fetchall()

        print("score\taccount_count")
        if not distribution:
            print("No scored accounts.")
        else:
            for score, account_count in distribution:
                print(f"{score}\t{account_count}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
