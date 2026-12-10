from pathlib import Path

import duckdb


QUERY = """
SELECT destination_address,
       COUNT(DISTINCT account_id) AS drained_accounts,
       SUM(amount_usd) AS total_usd
FROM scores
WHERE sig_mule_dest = 1
GROUP BY destination_address
ORDER BY total_usd DESC;
"""


DATABASE_PATH = Path(__file__).resolve().parent / "ato_mule.duckdb"


def main() -> None:
    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        result = connection.execute(QUERY)
        if result.description is None:
            print("Query completed; it did not return rows.")
            return

        column_names = [column[0] for column in result.description]
        print("\t".join(column_names))

        rows = result.fetchall()
        for row in rows:
            print("\t".join(str(value) for value in row))
        print(f"\nRows returned: {len(rows)}")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
