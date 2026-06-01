from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

try:
    import psycopg
except ImportError:
    psycopg = None


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SQLITE_PATH = ROOT_DIR / "data" / "actividades.db"
SCHEMA_PATH = Path(__file__).resolve().with_name("supabase_schema.sql")

TABLES = {
    "users": [
        "id",
        "username",
        "full_name",
        "role",
        "password_hash",
        "is_active",
        "management_only",
        "created_at",
    ],
    "activity_templates": [
        "id",
        "name",
        "name_en",
        "unit_name",
        "unit_name_en",
        "setup_minutes",
        "minutes_per_unit",
        "difficulty_factor",
        "active",
        "notes",
        "notes_en",
        "created_at",
    ],
    "assignments": [
        "id",
        "title",
        "template_id",
        "assigned_to",
        "created_by",
        "total_units",
        "daily_capacity_minutes",
        "priority",
        "priority_level",
        "is_group",
        "status",
        "start_date",
        "due_date",
        "department",
        "project",
        "tags",
        "notes",
        "created_at",
        "completed_at",
    ],
    "assignment_members": [
        "assignment_id",
        "user_id",
        "member_role",
        "created_at",
    ],
    "progress_entries": [
        "id",
        "assignment_id",
        "user_id",
        "entry_date",
        "units_done",
        "minutes_worked",
        "progress_percent",
        "blocker",
        "comment",
        "created_at",
    ],
    "incidents": [
        "id",
        "user_id",
        "incident_date",
        "incident_type",
        "title",
        "minutes",
        "notes",
        "created_at",
    ],
    "user_characteristics": [
        "id",
        "user_id",
        "characteristic_type",
        "value",
        "notes",
        "created_by",
        "created_at",
    ],
    "audit_log": [
        "id",
        "actor_user_id",
        "event_type",
        "entity_type",
        "entity_id",
        "before_json",
        "after_json",
        "notes",
        "created_at",
    ],
    "assignment_status_history": [
        "id",
        "assignment_id",
        "old_status",
        "new_status",
        "changed_by",
        "notes",
        "created_at",
    ],
    "assignment_comments": [
        "id",
        "assignment_id",
        "user_id",
        "comment",
        "created_at",
    ],
    "assignment_evidence": [
        "id",
        "assignment_id",
        "user_id",
        "title",
        "url",
        "notes",
        "created_at",
    ],
}

DEFAULT_VALUES = {
    "management_only": 0,
    "name_en": "",
    "unit_name_en": "",
    "notes_en": "",
    "is_group": 0,
    "priority_level": 3,
    "start_date": None,
    "department": "",
    "project": "",
    "tags": "",
    "progress_percent": 0,
    "member_role": "miembro",
    "title": "",
    "url": "",
    "comment": "",
}

ID_TABLES = [
    "users",
    "activity_templates",
    "assignments",
    "progress_entries",
    "incidents",
    "user_characteristics",
    "audit_log",
    "assignment_status_history",
    "assignment_comments",
    "assignment_evidence",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migra data/actividades.db de SQLite a Postgres/Supabase."
    )
    parser.add_argument(
        "--sqlite",
        default=str(DEFAULT_SQLITE_PATH),
        help="Ruta del archivo SQLite local.",
    )
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL", ""),
        help="URL de Postgres. Tambien puede venir de DATABASE_URL.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Borra tablas destino antes de importar. Usar solo si estas seguro.",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Permite importar aunque la base destino ya tenga datos.",
    )
    return parser.parse_args()


def require_psycopg() -> None:
    if psycopg is None:
        print("Falta psycopg. Ejecuta: pip install -r requirements.txt", file=sys.stderr)
        raise SystemExit(1)


def sqlite_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row["name"] for row in rows}


def create_schema(pg_conn) -> None:
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with pg_conn.cursor() as cursor:
        for statement in schema.split(";"):
            if statement.strip():
                cursor.execute(statement)


def reset_schema(pg_conn) -> None:
    with pg_conn.cursor() as cursor:
        for table in reversed(TABLES):
            cursor.execute(f"DROP TABLE IF EXISTS {table} CASCADE")


def target_row_count(pg_conn) -> int:
    with pg_conn.cursor() as cursor:
        total = 0
        for table in TABLES:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            total += int(cursor.fetchone()[0])
        return total


def rows_for_table(sqlite_conn: sqlite3.Connection, table: str, columns: list[str]) -> list[tuple]:
    existing = sqlite_columns(sqlite_conn, table)
    select_columns = [column for column in columns if column in existing]
    if not select_columns:
        return []

    rows = sqlite_conn.execute(
        f"SELECT {', '.join(select_columns)} FROM {table}"
    ).fetchall()
    output = []
    for row in rows:
        output.append(
            tuple(
                row[column] if column in existing else DEFAULT_VALUES.get(column)
                for column in columns
            )
        )
    return output


def conflict_clause(table: str) -> str:
    if table == "assignment_members":
        return "ON CONFLICT (assignment_id, user_id) DO NOTHING"
    if "id" in TABLES[table]:
        return "ON CONFLICT (id) DO NOTHING"
    return ""


def import_table(sqlite_conn: sqlite3.Connection, pg_conn, table: str) -> int:
    columns = TABLES[table]
    rows = rows_for_table(sqlite_conn, table, columns)
    if not rows:
        return 0

    column_sql = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    sql = (
        f"INSERT INTO {table} ({column_sql}) "
        f"VALUES ({placeholders}) {conflict_clause(table)}"
    )
    with pg_conn.cursor() as cursor:
        cursor.executemany(sql, rows)
    return len(rows)


def sync_sequences(pg_conn) -> None:
    with pg_conn.cursor() as cursor:
        for table in ID_TABLES:
            cursor.execute(
                f"""
                SELECT setval(
                    pg_get_serial_sequence('{table}', 'id'),
                    GREATEST(COALESCE(MAX(id), 1), 1),
                    COALESCE(MAX(id), 0) > 0
                )
                FROM {table}
                """
            )


def main() -> None:
    args = parse_args()
    require_psycopg()

    sqlite_path = Path(args.sqlite)
    if not sqlite_path.exists():
        print(f"No existe la base SQLite: {sqlite_path}", file=sys.stderr)
        raise SystemExit(1)

    database_url = args.database_url.strip()
    if not database_url:
        print("Falta DATABASE_URL de Postgres/Supabase.", file=sys.stderr)
        raise SystemExit(1)

    sqlite_conn = sqlite3.connect(sqlite_path)
    sqlite_conn.row_factory = sqlite3.Row

    with psycopg.connect(database_url) as pg_conn:
        if args.reset:
            reset_schema(pg_conn)
        create_schema(pg_conn)

        existing_rows = target_row_count(pg_conn)
        if existing_rows and not args.append and not args.reset:
            print(
                "La base destino ya tiene datos. Usa --append o --reset si eso es intencional.",
                file=sys.stderr,
            )
            raise SystemExit(1)

        for table in TABLES:
            imported = import_table(sqlite_conn, pg_conn, table)
            print(f"{table}: {imported} registros")

        sync_sequences(pg_conn)

    sqlite_conn.close()
    print("Migracion terminada.")


if __name__ == "__main__":
    main()
