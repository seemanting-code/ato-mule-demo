from pathlib import Path

import duckdb


BASE_DIR = Path(__file__).resolve().parent
TABLE_FILES = {
    "accounts": BASE_DIR / "data" / "accounts.csv",
    "security_events": BASE_DIR / "data" / "security_events.csv",
    "withdrawals": BASE_DIR / "data" / "withdrawals.csv",
}


def main() -> None:
    connection = duckdb.connect(str(BASE_DIR / "ato_mule.duckdb"))
    try:
        for table_name, csv_path in TABLE_FILES.items():
            connection.execute(
                f"CREATE OR REPLACE TABLE {table_name} "
                "AS SELECT * FROM read_csv_auto(?)",
                [str(csv_path)],
            )
            row_count = connection.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            ).fetchone()[0]
            print(f"{table_name}: {row_count} rows")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
