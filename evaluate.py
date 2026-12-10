from pathlib import Path

import duckdb

from score import SCORES_SQL


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = BASE_DIR / "ato_mule.duckdb"
ANSWER_KEY_PATH = BASE_DIR / "data" / "answer_key_ato.csv"

METRICS_SQL = """
WITH account_scores AS (
  SELECT
    account_id,
    MAX(sig_security_1h + sig_foreign_country + sig_first_time_dest + sig_mule_dest) AS score
  FROM scores
  GROUP BY account_id
),
flagged AS (
  SELECT account_id
  FROM account_scores
  WHERE score >= 3
)
SELECT
  (SELECT COUNT(*) FROM flagged f
   INNER JOIN ground_truth g USING (account_id)) AS true_positives,
  (SELECT COUNT(*) FROM flagged f
   LEFT JOIN ground_truth g USING (account_id)
   WHERE g.account_id IS NULL) AS false_positives,
  (SELECT COUNT(*) FROM ground_truth g
   LEFT JOIN flagged f USING (account_id)
   WHERE f.account_id IS NULL) AS false_negatives;
"""


def format_rate(value):
    if value is None:
        return "N/A (undefined because the denominator is zero)"
    return f"{value:.2%}"


def main():
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(f"Database file not found: {DATABASE_PATH}")
    if not ANSWER_KEY_PATH.is_file():
        raise FileNotFoundError(f"Ground-truth file not found: {ANSWER_KEY_PATH}")

    connection = duckdb.connect(str(DATABASE_PATH))
    try:
        connection.execute(SCORES_SQL)
        connection.execute(
            "CREATE OR REPLACE TEMP TABLE ground_truth AS "
            "SELECT DISTINCT account_id FROM read_csv_auto(?) "
            "WHERE account_id IS NOT NULL",
            [str(ANSWER_KEY_PATH)],
        )

        metrics = connection.execute(METRICS_SQL).fetchone()
        if metrics is None:
            raise RuntimeError("The evaluation query did not return metric counts.")
        true_positives, false_positives, false_negatives = metrics

        precision = (
            true_positives / (true_positives + false_positives)
            if true_positives + false_positives
            else None
        )
        recall = (
            true_positives / (true_positives + false_negatives)
            if true_positives + false_negatives
            else None
        )
        f1_denominator = 2 * true_positives + false_positives + false_negatives
        f1 = (
            2 * true_positives / f1_denominator
            if f1_denominator
            else None
        )

        print(f"True positives: {true_positives} - ATO accounts correctly flagged.")
        print(
            f"False positives: {false_positives} - innocent accounts flagged "
            "(users who would be wrongly blocked)."
        )
        print(f"False negatives: {false_negatives} - ATO accounts the rule missed.")
        print(
            f"Precision: {format_rate(precision)} - of flagged accounts, "
            "the share that are ATO."
        )
        print(
            f"Recall: {format_rate(recall)} - of all ground-truth ATO accounts, "
            "the share that were flagged."
        )
        print(
            f"F1: {format_rate(f1)} - one measure balancing precision "
            "and recall."
        )
    finally:
        connection.close()


if __name__ == "__main__":
    main()
