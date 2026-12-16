"""Guarded bootstrap for the frozen 045d7fd MySQL baseline.

Never use against an existing or production database.
"""
import argparse
import hashlib
import json
from pathlib import Path

from sqlalchemy import create_engine, inspect, text


ROOT = Path(__file__).resolve().parents[1]
DDL = ROOT / "db" / "bootstrap" / "historical_baseline_045d7fd.sql"
SIGNATURE = ROOT / "db" / "bootstrap" / "historical_baseline_045d7fd.signature.json"
BASELINE = "6f31cdd8d471"
TABLES = {
    "attendance", "circulars", "download_forms", "exam_schedules", "exams",
    "homework", "parent_profiles", "parent_students", "school_classes",
    "school_events", "student_fees", "student_results", "students",
    "teacher_classes", "teacher_profiles", "users",
}


def _table_signature(inspector, table):
    return {
        "columns": [{key: (str(value) if key == "type" else value) for key, value in ((key, column.get(key)) for key in ("name", "type", "nullable", "default", "autoincrement"))} for column in inspector.get_columns(table)],
        "pk": inspector.get_pk_constraint(table),
        "indexes": inspector.get_indexes(table),
        "unique": inspector.get_unique_constraints(table),
        "foreign": inspector.get_foreign_keys(table),
    }


def _validate(conn, _sql):
    expected = json.loads(SIGNATURE.read_text(encoding="utf-8"))
    inspector = inspect(conn)
    actual = set(inspector.get_table_names())
    if actual != TABLES:
        raise SystemExit(f"Baseline validation failed; expected {len(TABLES)} tables, got {len(actual)}")
    for table, signature in expected.items():
        actual_signature = _table_signature(inspector, table)
        if actual_signature != signature:
            raise SystemExit(f"Historical schema signature mismatch in {table}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--confirm-database", required=True)
    args = parser.parse_args()
    if not args.database_url.startswith("mysql+"):
        raise SystemExit("Refusing non-MySQL URL")
    engine = create_engine(args.database_url, hide_parameters=True)
    database = engine.url.database or ""
    if not database.startswith("rosary_bootstrap_") or args.confirm_database != database:
        raise SystemExit("Target must be an explicitly confirmed rosary_bootstrap_* database")
    digest = hashlib.sha256(DDL.read_bytes()).hexdigest()
    with engine.begin() as conn:
        existing = set(inspect(conn).get_table_names())
        if existing:
            raise SystemExit("Refusing non-empty schema; dispose and recreate the test database")
        sql = DDL.read_text(encoding="utf-8")
        for statement in (part.strip() for part in sql.split(";") if part.strip()):
            conn.execute(text(statement))
        _validate(conn, sql)
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES (:revision)"), {"revision": BASELINE})
    print({"status": "bootstrapped", "database": database, "tables": len(TABLES), "ddl_sha256": digest, "baseline": BASELINE})


if __name__ == "__main__":
    main()
