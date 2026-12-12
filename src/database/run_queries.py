"""AntiGem — Amazon Prime CartSense Analytics
src/database/run_queries.py

Phase 5: Execute SQL queries against the SQLite database.

Runs:
    sql/queries.sql          — all analysis queries (PRD + documented)
    sql/validation_queries.sql — data-quality and reconciliation checks

Prints results for the analyst and writes validation results to
outputs/logs/validation_results.txt.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config.settings import DB_FILE  # noqa: E402
from src.database.connect import get_connection, close_connection  # noqa: E402

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
SQL_DIR = os.path.join(PROJECT_ROOT, "sql")
VALIDATION_OUTPUT = os.path.join(
    PROJECT_ROOT, "outputs", "logs", "validation_results.txt"
)


def _read_sql(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _split_statements(sql: str):
    """Split a SQL script into individual statements, skipping comment-only lines.

    Removes full-line comments (starting with --) before splitting on semicolons
    so that comment lines are not executed as empty statements.
    """
    cleaned_lines = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped == "" or stripped.startswith("--"):
            continue
        cleaned_lines.append(line)
    cleaned_sql = "\n".join(cleaned_lines)
    return [s.strip() for s in cleaned_sql.split(";") if s.strip()]


def run_queries(db_file: str = DB_FILE) -> dict:
    """Execute queries.sql and return each statement's result as a list of dicts.

    SQLite's execute() runs one statement at a time, so the script is split on
    semicolons and each statement is executed individually.
    """
    sql = _read_sql(os.path.join(SQL_DIR, "queries.sql"))
    statements = _split_statements(sql)

    conn = get_connection(db_file)
    results = {}
    try:
        for stmt in statements:
            # Use the first meaningful word(s) as a label
            first_words = " ".join(stmt.split()[:3]).upper()
            label = first_words[:60]
            cur = conn.execute(stmt)
            rows = [dict(r) for r in cur.fetchall()]
            results[label] = rows
    finally:
        close_connection(conn)

    return results


def run_validation_queries(db_file: str = DB_FILE) -> dict:
    """Execute validation_queries.sql and return pass/fail results."""
    sql = _read_sql(os.path.join(SQL_DIR, "validation_queries.sql"))
    statements = _split_statements(sql)

    conn = get_connection(db_file)
    results = {}
    try:
        for stmt in statements:
            first_words = " ".join(stmt.split()[:4]).upper()
            label = first_words[:60]
            cur = conn.execute(stmt)
            row = cur.fetchone()
            if row is not None:
                results[label] = dict(row)
            else:
                results[label] = {}
    finally:
        close_connection(conn)

    return results


def print_query_results(results: dict) -> None:
    """Pretty-print query results for the analyst."""
    print("=" * 70)
    print("SQL QUERY RESULTS")
    print("=" * 70)
    for label, rows in results.items():
        print(f"\n-- {label} --")
        if not rows:
            print("  (no rows)")
            continue
        # Print column headers
        cols = list(rows[0].keys())
        print("  | " + " | ".join(cols) + " |")
        print("  |" + "|".join(["---"] * len(cols)) + "|")
        for row in rows[:15]:  # limit display to first 15 rows
            vals = [str(row[c]) for c in cols]
            print("  | " + " | ".join(vals) + " |")
        if len(rows) > 15:
            print(f"  ... ({len(rows) - 15} more rows not shown)")


def print_validation_results(results: dict) -> None:
    """Pretty-print validation pass/fail results."""
    print("\n" + "=" * 70)
    print("DATA VALIDATION RESULTS")
    print("=" * 70)
    all_pass = True
    for label, row in results.items():
        result = row.get("result", "?") if isinstance(row, dict) else "?"
        issues = row.get("issues", row.get("duplicates", 0)) if isinstance(row, dict) else 0
        status = "PASS" if result == "PASS" else "FAIL"
        if status == "FAIL":
            all_pass = False
        print(f"  [{status}] {label}  (issues={issues})")
    print(f"\nOverall: {'ALL VALIDATIONS PASSED' if all_pass else 'SOME VALIDATIONS FAILED'}")
    print("=" * 70)
    return all_pass


def save_validation_results(results: dict) -> None:
    """Write validation results to outputs/logs/validation_results.txt."""
    os.makedirs(os.path.dirname(VALIDATION_OUTPUT), exist_ok=True)
    lines = ["DATA VALIDATION RESULTS", "=" * 70, ""]
    all_pass = True
    for label, row in results.items():
        result = row.get("result", "?") if isinstance(row, dict) else "?"
        status = "PASS" if result == "PASS" else "FAIL"
        if status == "FAIL":
            all_pass = False
        lines.append(f"[{status}] {label}")
    lines.append("")
    lines.append(f"Overall: {'ALL VALIDATIONS PASSED' if all_pass else 'SOME FAILED'}")
    with open(VALIDATION_OUTPUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\nValidation results saved to: {VALIDATION_OUTPUT}")


def main() -> None:
    """CLI entry point: run all queries and validations."""
    if not os.path.isfile(DB_FILE):
        print(f"Database not found: {DB_FILE}", file=sys.stderr)
        print("Run src/database/load_to_sqlite.py first.", file=sys.stderr)
        sys.exit(1)

    results = run_queries(DB_FILE)
    print_query_results(results)

    validation = run_validation_queries(DB_FILE)
    all_pass = print_validation_results(validation)
    save_validation_results(validation)

    if not all_pass:
        sys.exit(1)


if __name__ == "__main__":
    main()
