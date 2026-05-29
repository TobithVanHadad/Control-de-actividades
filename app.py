from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # Optional: only needed when DATABASE_URL points to Postgres.
    psycopg = None
    dict_row = None


APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
DB_PATH = DATA_DIR / "actividades.db"
POSTGRES_ALIAS_RE = re.compile(r"\bAS\s+([A-Za-z_][A-Za-z0-9_]*)", re.IGNORECASE)
DB_INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
if psycopg is not None:
    DB_INTEGRITY_ERRORS = DB_INTEGRITY_ERRORS + (psycopg.IntegrityError,)

ROLES = ("admin", "jefe", "usuario")
STATUSES = (
    "activa",
    "en proceso",
    "bloqueada",
    "enviada a revision",
    "aprobada",
    "retrabajo",
    "terminada",
    "cancelada",
)
PRIORITIES = ("normal", "alta", "urgente", "baja")
INCIDENT_TYPES = ("meeting", "capacitacion", "bloqueo operativo", "otro")
PRIORITY_COLOR_MAP = {
    "urgente": "#dc2626",
    "alta": "#f59e0b",
    "normal": "#16a34a",
    "baja": "#64748b",
}
PRIORITY_CELL_STYLES = {
    "urgente": "background-color: #fee2e2; color: #991b1b; font-weight: 700;",
    "urgent": "background-color: #fee2e2; color: #991b1b; font-weight: 700;",
    "alta": "background-color: #fef3c7; color: #92400e; font-weight: 700;",
    "high": "background-color: #fef3c7; color: #92400e; font-weight: 700;",
    "normal": "background-color: #dcfce7; color: #166534; font-weight: 700;",
    "baja": "background-color: #e2e8f0; color: #334155; font-weight: 700;",
    "low": "background-color: #e2e8f0; color: #334155; font-weight: 700;",
}
USER_CHARACTERISTIC_TYPES = (
    "marca realizada",
    "especialidad",
    "certificacion",
    "habilidad",
    "experiencia",
    "otra",
)
LANGUAGES = {"es": "Espanol", "en": "English"}
DEFAULT_LANGUAGE = "es"

OPTION_LABELS = {
    "activa": {"es": "activa", "en": "active"},
    "en proceso": {"es": "en proceso", "en": "in progress"},
    "bloqueada": {"es": "bloqueada", "en": "blocked"},
    "enviada a revision": {"es": "enviada a revision", "en": "sent for review"},
    "aprobada": {"es": "aprobada", "en": "approved"},
    "retrabajo": {"es": "retrabajo", "en": "rework"},
    "terminada": {"es": "terminada", "en": "completed"},
    "cancelada": {"es": "cancelada", "en": "cancelled"},
    "normal": {"es": "normal", "en": "normal"},
    "alta": {"es": "alta", "en": "high"},
    "urgente": {"es": "urgente", "en": "urgent"},
    "baja": {"es": "baja", "en": "low"},
    "meeting": {"es": "meeting", "en": "meeting"},
    "capacitacion": {"es": "capacitacion", "en": "training"},
    "bloqueo operativo": {"es": "bloqueo operativo", "en": "operational blocker"},
    "otro": {"es": "otro", "en": "other"},
    "grupal": {"es": "grupal", "en": "group"},
    "individual": {"es": "individual", "en": "individual"},
    "Semana": {"es": "Semana", "en": "Week"},
    "Mes": {"es": "Mes", "en": "Month"},
}

I18N = {
    "language": {"es": "Idioma", "en": "Language"},
    "app_title": {"es": "Control de actividades", "en": "Activity control"},
    "app_caption": {
        "es": "Control interno de avances, tiempos y actividades.",
        "en": "Internal control for progress, time, and activities.",
    },
    "user": {"es": "Usuario", "en": "User"},
    "password": {"es": "Contrasena", "en": "Password"},
    "login": {"es": "Entrar", "en": "Sign in"},
    "logout": {"es": "Salir", "en": "Sign out"},
    "bad_login": {"es": "Usuario o contrasena incorrectos.", "en": "Incorrect user or password."},
    "menu": {"es": "Menu", "en": "Menu"},
    "menu.dashboard": {"es": "Dashboard", "en": "Dashboard"},
    "menu.progress": {"es": "Mis avances", "en": "My progress"},
    "menu.self_assign": {"es": "Autoasignar", "en": "Self-assign"},
    "menu.incidents": {"es": "Incidentes", "en": "Incidents"},
    "menu.reports": {"es": "Reportes", "en": "Reports"},
    "menu.assignments": {"es": "Asignaciones", "en": "Assignments"},
    "menu.catalog": {"es": "Catalogo", "en": "Catalog"},
    "menu.audit": {"es": "Auditoria", "en": "Audit"},
    "menu.users": {"es": "Usuarios", "en": "Users"},
    "no_permission": {"es": "No tienes permiso para esta seccion.", "en": "You do not have permission for this section."},
    "admin_only": {"es": "Solo admin puede administrar usuarios.", "en": "Only admin can manage users."},
    "save": {"es": "Guardar", "en": "Save"},
    "save_changes": {"es": "Guardar cambios", "en": "Save changes"},
    "download_excel": {"es": "Descargar Excel", "en": "Download Excel"},
    "dashboard": {"es": "Dashboard", "en": "Dashboard"},
    "no_assignments_yet": {"es": "Todavia no hay asignaciones.", "en": "There are no assignments yet."},
    "open_assignments": {"es": "Asignaciones abiertas", "en": "Open assignments"},
    "completed": {"es": "Terminadas", "en": "Completed"},
    "avg_progress": {"es": "Avance promedio", "en": "Average progress"},
    "late": {"es": "Atrasadas", "en": "Late"},
    "weekly_timeline": {"es": "Linea de tiempo semanal", "en": "Weekly timeline"},
    "monthly_projection": {"es": "Proyeccion mensual", "en": "Monthly projection"},
    "assignment_progress": {"es": "Avance por asignacion", "en": "Progress by assignment"},
    "estimated_vs_actual": {"es": "Tiempo estimado vs real reportado", "en": "Estimated vs reported time"},
    "detail": {"es": "Detalle", "en": "Detail"},
    "my_progress": {"es": "Mis avances", "en": "My progress"},
    "no_my_assignments": {"es": "No tienes asignaciones.", "en": "You have no assignments."},
    "no_open_assignments": {"es": "No tienes asignaciones abiertas.", "en": "You have no open assignments."},
    "assignment": {"es": "Asignacion", "en": "Assignment"},
    "progress": {"es": "Avance", "en": "Progress"},
    "pending": {"es": "Pendiente", "en": "Pending"},
    "remaining_time": {"es": "Tiempo pendiente est.", "en": "Estimated remaining time"},
    "date": {"es": "Fecha", "en": "Date"},
    "minutes_worked": {"es": "Minutos trabajados", "en": "Minutes worked"},
    "blocker_reason": {"es": "Bloqueo o motivo de atraso", "en": "Blocker or delay reason"},
    "comment": {"es": "Comentario", "en": "Comment"},
    "save_progress": {"es": "Guardar avance", "en": "Save progress"},
    "progress_required": {
        "es": "Registra unidades, minutos o un bloqueo.",
        "en": "Enter units, minutes, or a blocker.",
    },
    "progress_saved": {"es": "Avance guardado.", "en": "Progress saved."},
    "history": {"es": "Historial", "en": "History"},
    "assignments": {"es": "Asignaciones", "en": "Assignments"},
    "need_users_templates": {
        "es": "Necesitas usuarios y actividades activas para asignar trabajo.",
        "en": "You need users and active activities before assigning work.",
    },
    "assignment_title": {"es": "Titulo de asignacion", "en": "Assignment title"},
    "activity": {"es": "Actividad", "en": "Activity"},
    "responsible": {"es": "Responsable", "en": "Owner"},
    "group_assignment": {"es": "Asignacion grupal", "en": "Group assignment"},
    "group_members": {"es": "Miembros del grupo", "en": "Group members"},
    "total_quantity": {"es": "Cantidad total", "en": "Total quantity"},
    "effective_hours": {"es": "Horas efectivas por dia para estimar", "en": "Effective hours per day for estimates"},
    "priority": {"es": "Prioridad", "en": "Priority"},
    "use_due_date": {"es": "Usar fecha compromiso", "en": "Use due date"},
    "due_date": {"es": "Fecha compromiso", "en": "Due date"},
    "notes": {"es": "Notas", "en": "Notes"},
    "create_assignment": {"es": "Crear asignacion", "en": "Create assignment"},
    "write_title": {"es": "Escribe un titulo.", "en": "Enter a title."},
    "assignment_created": {"es": "Asignacion creada.", "en": "Assignment created."},
    "current_assignments": {"es": "Asignaciones actuales", "en": "Current assignments"},
    "no_created_assignments": {"es": "Todavia no hay asignaciones creadas.", "en": "No assignments have been created yet."},
    "open": {"es": "Abiertas", "en": "Open"},
    "historical": {"es": "Historico", "en": "History"},
    "edit_assignment": {"es": "Editar asignacion", "en": "Edit assignment"},
    "cancel_assignment": {"es": "Cancelar asignacion", "en": "Cancel assignment"},
    "status": {"es": "Estatus", "en": "Status"},
    "new_status": {"es": "Nuevo estatus", "en": "New status"},
    "self_assign": {"es": "Autoasignar", "en": "Self-assign"},
    "self_assign_caption": {
        "es": "Elige una actividad activa del catalogo y crea una asignacion para ti.",
        "en": "Choose an active catalog activity and create an assignment for yourself.",
    },
    "catalog_activity": {"es": "Actividad del catalogo", "en": "Catalog activity"},
    "self_assign_submit": {"es": "Autoasignarme", "en": "Assign to me"},
    "self_assigned": {"es": "Actividad autoasignada.", "en": "Activity assigned to you."},
    "catalog": {"es": "Catalogo de actividades", "en": "Activity catalog"},
    "activity_es": {"es": "Actividad en espanol", "en": "Activity in Spanish"},
    "activity_en": {"es": "Actividad en ingles", "en": "Activity in English"},
    "unit_es": {"es": "Unidad en espanol", "en": "Unit in Spanish"},
    "unit_en": {"es": "Unidad en ingles", "en": "Unit in English"},
    "setup_minutes": {"es": "Minutos fijos/preparacion", "en": "Fixed/setup minutes"},
    "minutes_per_unit": {"es": "Minutos por unidad", "en": "Minutes per unit"},
    "difficulty_factor": {"es": "Factor de dificultad", "en": "Difficulty factor"},
    "standard_notes_es": {"es": "Notas del estandar en espanol", "en": "Standard notes in Spanish"},
    "standard_notes_en": {"es": "Notas del estandar en ingles", "en": "Standard notes in English"},
    "save_activity": {"es": "Guardar actividad", "en": "Save activity"},
    "activity_required": {
        "es": "Actividad y unidad en espanol son obligatorias.",
        "en": "Activity and unit in Spanish are required.",
    },
    "activity_saved": {"es": "Actividad guardada.", "en": "Activity saved."},
    "activity_updated": {"es": "Actividad actualizada.", "en": "Activity updated."},
    "activity_exists": {"es": "Ya existe una actividad con ese nombre.", "en": "An activity with that name already exists."},
    "other_activity_exists": {"es": "Ya existe otra actividad con ese nombre.", "en": "Another activity with that name already exists."},
    "edit_activity": {"es": "Editar actividad existente", "en": "Edit existing activity"},
    "active": {"es": "Activa", "en": "Active"},
    "incidents": {"es": "Incidentes", "en": "Incidents"},
    "incidents_caption": {
        "es": "Registra tiempo no productivo como meetings, capacitacion, bloqueos u otros eventos.",
        "en": "Log non-productive time such as meetings, training, blockers, or other events.",
    },
    "register_for": {"es": "Registrar para", "en": "Register for"},
    "type": {"es": "Tipo", "en": "Type"},
    "title": {"es": "Titulo", "en": "Title"},
    "minutes": {"es": "Minutos", "en": "Minutes"},
    "save_incident": {"es": "Guardar incidente", "en": "Save incident"},
    "minutes_required": {"es": "Registra minutos mayores a cero.", "en": "Enter minutes greater than zero."},
    "incident_saved": {"es": "Incidente guardado.", "en": "Incident saved."},
    "last_incidents": {"es": "Ultimos incidentes", "en": "Latest incidents"},
    "reports": {"es": "Reportes", "en": "Reports"},
    "reports_caption": {
        "es": "Cortes semanales y mensuales con avances, horas productivas e incidentes.",
        "en": "Weekly and monthly cuts with progress, productive hours, and incidents.",
    },
    "period": {"es": "Periodo", "en": "Period"},
    "period_date": {"es": "Fecha dentro del periodo", "en": "Date within period"},
    "all": {"es": "Todos", "en": "All"},
    "productive_hours": {"es": "Horas productivas", "en": "Productive hours"},
    "incident_hours": {"es": "Horas incidentes", "en": "Incident hours"},
    "training": {"es": "Capacitacion", "en": "Training"},
    "summary_by_owner": {"es": "Resumen por responsable", "en": "Summary by owner"},
    "incidents_by_type": {"es": "Incidentes por tipo", "en": "Incidents by type"},
    "download_report": {"es": "Descargar reporte Excel", "en": "Download report Excel"},
}

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = [
    "#d71920",
    "#f2c230",
    "#151515",
    "#16a34a",
    "#8a6f2a",
    "#6b7280",
]


def current_lang() -> str:
    language = st.session_state.get("language", DEFAULT_LANGUAGE)
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def t(key: str) -> str:
    values = I18N.get(key)
    if not values:
        return key
    return values.get(current_lang()) or values.get(DEFAULT_LANGUAGE) or key


def option_label(value: object) -> str:
    text = str(value)
    values = OPTION_LABELS.get(text)
    if not values:
        return text
    return values.get(current_lang()) or values.get(DEFAULT_LANGUAGE) or text


def localized_text(es_value: object, en_value: object = "") -> str:
    es_text = "" if es_value is None else str(es_value)
    en_text = "" if en_value is None else str(en_value)
    if current_lang() == "en" and en_text.strip():
        return en_text
    return es_text


def localized_template_label(row: Any) -> str:
    name = localized_text(row["name"], row["name_en"] if "name_en" in row.keys() else "")
    unit = localized_text(
        row["unit_name"], row["unit_name_en"] if "unit_name_en" in row.keys() else ""
    )
    return f"{name} - {t('unit_es').split(' ')[0].lower()}: {unit}"


def localize_option_values(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    mapping = {
        value: labels.get(current_lang(), labels.get(DEFAULT_LANGUAGE, value))
        for value, labels in OPTION_LABELS.items()
    }
    return df.replace(mapping)


def database_url() -> str:
    env_url = os.environ.get("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    try:
        return str(st.secrets.get("DATABASE_URL", "")).strip()
    except Exception:
        return ""


def using_postgres() -> bool:
    return bool(database_url())


def adapt_sql(sql: str) -> str:
    if not using_postgres():
        return sql

    adapted = sql.replace("?", "%s")
    adapted = adapted.replace(
        "GROUP_CONCAT(u.full_name, ', ')",
        "STRING_AGG(u.full_name, ', ')",
    )
    adapted = adapted.replace(
        "GROUP_CONCAT(u.username, ', ')",
        "STRING_AGG(u.username, ', ')",
    )

    def quote_alias(match: re.Match[str]) -> str:
        alias = match.group(1)
        if alias.upper() == "IDENTITY":
            return match.group(0)
        return f'AS "{alias}"'

    return POSTGRES_ALIAS_RE.sub(quote_alias, adapted)


def get_conn() -> Any:
    if using_postgres():
        if psycopg is None or dict_row is None:
            raise RuntimeError(
                "DATABASE_URL esta configurado, pero falta instalar psycopg. "
                "Ejecuta: pip install -r requirements.txt"
            )
        return psycopg.connect(database_url(), row_factory=dict_row)

    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def db_execute(conn: Any, sql: str, params: tuple | list = ()) -> Any:
    return conn.execute(adapt_sql(sql), params)


def db_execute_many(conn: Any, sql: str, params: Iterable[tuple]) -> Any:
    cursor = conn.cursor()
    cursor.executemany(adapt_sql(sql), list(params))
    return cursor


def configure_database(conn: Any) -> None:
    if using_postgres():
        return
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.OperationalError:
        # If another Streamlit session is opening the DB at the same moment,
        # keep using the default journal mode instead of blocking the app.
        pass


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, digest = stored_hash.split("$", 1)
    except ValueError:
        return False

    candidate = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, digest)


def run_postgres_schema(conn: Any) -> None:
    schema = """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin', 'jefe', 'usuario')),
        password_hash TEXT NOT NULL,
        is_active INTEGER NOT NULL DEFAULT 1,
        management_only INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS activity_templates (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        name_en TEXT NOT NULL DEFAULT '',
        unit_name TEXT NOT NULL,
        unit_name_en TEXT NOT NULL DEFAULT '',
        setup_minutes DOUBLE PRECISION NOT NULL DEFAULT 0,
        minutes_per_unit DOUBLE PRECISION NOT NULL DEFAULT 1,
        difficulty_factor DOUBLE PRECISION NOT NULL DEFAULT 1,
        active INTEGER NOT NULL DEFAULT 1,
        notes TEXT NOT NULL DEFAULT '',
        notes_en TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS assignments (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        title TEXT NOT NULL,
        template_id INTEGER NOT NULL REFERENCES activity_templates(id),
        assigned_to INTEGER NOT NULL REFERENCES users(id),
        created_by INTEGER NOT NULL REFERENCES users(id),
        total_units DOUBLE PRECISION NOT NULL,
        daily_capacity_minutes DOUBLE PRECISION NOT NULL DEFAULT 420,
        priority TEXT NOT NULL DEFAULT 'normal',
        is_group INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'activa',
        due_date DATE,
        notes TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS assignment_members (
        assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id),
        member_role TEXT NOT NULL DEFAULT 'miembro',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (assignment_id, user_id)
    );

    CREATE TABLE IF NOT EXISTS progress_entries (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id),
        entry_date DATE NOT NULL,
        units_done DOUBLE PRECISION NOT NULL DEFAULT 0,
        minutes_worked DOUBLE PRECISION NOT NULL DEFAULT 0,
        blocker TEXT NOT NULL DEFAULT '',
        comment TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS incidents (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id),
        incident_date DATE NOT NULL,
        incident_type TEXT NOT NULL,
        title TEXT NOT NULL,
        minutes DOUBLE PRECISION NOT NULL DEFAULT 0,
        notes TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS user_characteristics (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        characteristic_type TEXT NOT NULL,
        value TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        created_by INTEGER REFERENCES users(id),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        actor_user_id INTEGER REFERENCES users(id),
        event_type TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        entity_id INTEGER,
        before_json TEXT NOT NULL DEFAULT '',
        after_json TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS assignment_status_history (
        id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
        old_status TEXT,
        new_status TEXT NOT NULL,
        changed_by INTEGER REFERENCES users(id),
        notes TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE INDEX IF NOT EXISTS idx_progress_entries_date
        ON progress_entries(entry_date);

    CREATE INDEX IF NOT EXISTS idx_assignment_members_user
        ON assignment_members(user_id);

    CREATE INDEX IF NOT EXISTS idx_incidents_date
        ON incidents(incident_date);

    CREATE INDEX IF NOT EXISTS idx_incidents_user
        ON incidents(user_id);

    CREATE INDEX IF NOT EXISTS idx_user_characteristics_user
        ON user_characteristics(user_id);

    CREATE INDEX IF NOT EXISTS idx_audit_log_entity
        ON audit_log(entity_type, entity_id);

    CREATE INDEX IF NOT EXISTS idx_assignment_status_history_assignment
        ON assignment_status_history(assignment_id);
    """
    for statement in schema.split(";"):
        if statement.strip():
            conn.execute(statement)


def table_columns(conn: Any, table_name: str) -> set[str]:
    if using_postgres():
        rows = db_execute(
            conn,
            """
            SELECT column_name AS name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = ?
            """,
            (table_name,),
        ).fetchall()
    else:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


@st.cache_resource(show_spinner=False)
def init_db() -> None:
    with get_conn() as conn:
        configure_database(conn)
        if using_postgres():
            run_postgres_schema(conn)
        else:
            conn.executescript(
                """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'jefe', 'usuario')),
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS activity_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                name_en TEXT NOT NULL DEFAULT '',
                unit_name TEXT NOT NULL,
                unit_name_en TEXT NOT NULL DEFAULT '',
                setup_minutes REAL NOT NULL DEFAULT 0,
                minutes_per_unit REAL NOT NULL DEFAULT 1,
                difficulty_factor REAL NOT NULL DEFAULT 1,
                active INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
                notes_en TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                template_id INTEGER NOT NULL REFERENCES activity_templates(id),
                assigned_to INTEGER NOT NULL REFERENCES users(id),
                created_by INTEGER NOT NULL REFERENCES users(id),
                total_units REAL NOT NULL,
                daily_capacity_minutes REAL NOT NULL DEFAULT 420,
                priority TEXT NOT NULL DEFAULT 'normal',
                is_group INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'activa',
                due_date TEXT,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS assignment_members (
                assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id),
                member_role TEXT NOT NULL DEFAULT 'miembro',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (assignment_id, user_id)
            );

            CREATE TABLE IF NOT EXISTS progress_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id),
                entry_date TEXT NOT NULL,
                units_done REAL NOT NULL DEFAULT 0,
                minutes_worked REAL NOT NULL DEFAULT 0,
                blocker TEXT NOT NULL DEFAULT '',
                comment TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                incident_date TEXT NOT NULL,
                incident_type TEXT NOT NULL,
                title TEXT NOT NULL,
                minutes REAL NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS user_characteristics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                characteristic_type TEXT NOT NULL,
                value TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_by INTEGER REFERENCES users(id),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_user_id INTEGER REFERENCES users(id),
                event_type TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                entity_id INTEGER,
                before_json TEXT NOT NULL DEFAULT '',
                after_json TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS assignment_status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
                old_status TEXT,
                new_status TEXT NOT NULL,
                changed_by INTEGER REFERENCES users(id),
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_progress_entries_date
                ON progress_entries(entry_date);

            CREATE INDEX IF NOT EXISTS idx_assignment_members_user
                ON assignment_members(user_id);

            CREATE INDEX IF NOT EXISTS idx_incidents_date
                ON incidents(incident_date);

            CREATE INDEX IF NOT EXISTS idx_incidents_user
                ON incidents(user_id);

            CREATE INDEX IF NOT EXISTS idx_user_characteristics_user
                ON user_characteristics(user_id);

            CREATE INDEX IF NOT EXISTS idx_audit_log_entity
                ON audit_log(entity_type, entity_id);

            CREATE INDEX IF NOT EXISTS idx_assignment_status_history_assignment
                ON assignment_status_history(assignment_id);
            """
            )

        user_columns = table_columns(conn, "users")
        if "management_only" not in user_columns:
            db_execute(
                conn,
                "ALTER TABLE users ADD COLUMN management_only INTEGER NOT NULL DEFAULT 0"
            )

        assignment_columns = table_columns(conn, "assignments")
        if "is_group" not in assignment_columns:
            db_execute(
                conn,
                "ALTER TABLE assignments ADD COLUMN is_group INTEGER NOT NULL DEFAULT 0"
            )

        template_columns = table_columns(conn, "activity_templates")
        if "name_en" not in template_columns:
            db_execute(
                conn,
                "ALTER TABLE activity_templates ADD COLUMN name_en TEXT NOT NULL DEFAULT ''"
            )
        if "unit_name_en" not in template_columns:
            db_execute(
                conn,
                "ALTER TABLE activity_templates ADD COLUMN unit_name_en TEXT NOT NULL DEFAULT ''"
            )
        if "notes_en" not in template_columns:
            db_execute(
                conn,
                "ALTER TABLE activity_templates ADD COLUMN notes_en TEXT NOT NULL DEFAULT ''"
            )

        admin_exists = db_execute(
            conn,
            "SELECT 1 FROM users WHERE username = ?",
            ("admin",),
        ).fetchone()
        if not admin_exists:
            db_execute(
                conn,
                """
                INSERT INTO users (username, full_name, role, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                ("admin", "Administrador", "admin", hash_password("admin123")),
            )

        templates_count = db_execute(
            conn,
            "SELECT COUNT(*) AS total FROM activity_templates"
        ).fetchone()["total"]
        if templates_count == 0:
            db_execute_many(
                conn,
                """
                INSERT INTO activity_templates
                    (name, name_en, unit_name, unit_name_en, setup_minutes, minutes_per_unit, difficulty_factor, notes, notes_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "Revision de etiquetas",
                        "Label review",
                        "SKU",
                        "SKU",
                        20,
                        2.5,
                        1,
                        "Ejemplo inicial editable.",
                        "Editable initial example.",
                    ),
                    (
                        "Carga de evidencia",
                        "Evidence upload",
                        "archivo",
                        "file",
                        10,
                        4,
                        1,
                        "Ejemplo inicial editable.",
                        "Editable initial example.",
                    ),
                ],
            )

        engineering_template_exists = db_execute(
            conn,
            "SELECT 1 FROM activity_templates WHERE name = ?",
            ("Revision informacion ingenieria etiqueta",),
        ).fetchone()
        if not engineering_template_exists:
            db_execute(
                conn,
                """
                INSERT INTO activity_templates
                    (name, name_en, unit_name, unit_name_en, setup_minutes, minutes_per_unit, difficulty_factor, notes, notes_en)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "Revision informacion ingenieria etiqueta",
                    "Engineering label information review",
                    "SKU",
                    "SKU",
                    0,
                    84,
                    1,
                    "Estandar piloto basado en MASTER ETIQUETAS: 5 SKU por persona por dia, asumiendo 7 horas efectivas. Recalcular tras 2 semanas con minutos reales.",
                    "Pilot standard based on MASTER ETIQUETAS: 5 SKUs per person per day, assuming 7 effective hours. Recalculate after 2 weeks with real minutes.",
                ),
            )


def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_conn() as conn:
        if using_postgres():
            cursor = db_execute(conn, sql, params)
            rows = cursor.fetchall()
            columns = [
                column.name if hasattr(column, "name") else column[0]
                for column in (cursor.description or [])
            ]
            return pd.DataFrame(rows, columns=columns)
        return pd.read_sql_query(sql, conn, params=params)


def fetch_all(sql: str, params: tuple = ()) -> list[Any]:
    with get_conn() as conn:
        return db_execute(conn, sql, params).fetchall()


def fetch_one(sql: str, params: tuple = ()) -> Any | None:
    with get_conn() as conn:
        return db_execute(conn, sql, params).fetchone()


def execute(sql: str, params: tuple = ()) -> None:
    with get_conn() as conn:
        db_execute(conn, sql, params)


def execute_returning_id(sql: str, params: tuple = ()) -> int:
    with get_conn() as conn:
        if using_postgres():
            returning_sql = sql.strip().rstrip(";")
            if "RETURNING" not in returning_sql.upper():
                returning_sql = f"{returning_sql} RETURNING id"
            cursor = db_execute(conn, returning_sql, params)
            row = cursor.fetchone()
            return int(row["id"])
        cursor = db_execute(conn, sql, params)
        return int(cursor.lastrowid)


def row_to_dict(row: Any | None) -> dict:
    return dict(row) if row else {}


def json_dump(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def audit_event(
    event_type: str,
    entity_type: str,
    entity_id: int | None,
    before: dict | None = None,
    after: dict | None = None,
    notes: str = "",
    actor_user_id: int | None = None,
) -> None:
    execute(
        """
        INSERT INTO audit_log
            (actor_user_id, event_type, entity_type, entity_id, before_json, after_json, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_user_id,
            event_type,
            entity_type,
            entity_id,
            json_dump(before or {}),
            json_dump(after or {}),
            notes.strip(),
        ),
    )


def assignment_snapshot(assignment_id: int) -> dict:
    return row_to_dict(
        fetch_one(
            """
            SELECT
                id,
                title,
                template_id,
                assigned_to,
                created_by,
                total_units,
                daily_capacity_minutes,
                priority,
                is_group,
                status,
                due_date,
                notes,
                created_at,
                completed_at
            FROM assignments
            WHERE id = ?
            """,
            (assignment_id,),
        )
    )


def set_assignment_status(
    assignment_id: int,
    new_status: str,
    actor_user_id: int | None,
    notes: str = "",
) -> None:
    before = assignment_snapshot(assignment_id)
    old_status = before.get("status")

    execute(
        """
        UPDATE assignments
        SET status = ?,
            completed_at = CASE
                WHEN ? = 'terminada' AND completed_at IS NULL THEN CURRENT_TIMESTAMP
                WHEN ? != 'terminada' THEN NULL
                ELSE completed_at
            END
        WHERE id = ?
        """,
        (new_status, new_status, new_status, assignment_id),
    )

    after = assignment_snapshot(assignment_id)
    if old_status != new_status:
        execute(
            """
            INSERT INTO assignment_status_history
                (assignment_id, old_status, new_status, changed_by, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (assignment_id, old_status, new_status, actor_user_id, notes.strip()),
        )
    audit_event(
        "status_change",
        "assignment",
        assignment_id,
        before=before,
        after=after,
        notes=notes,
        actor_user_id=actor_user_id,
    )


def assignment_member_ids(assignment_id: int) -> list[int]:
    rows = fetch_all(
        "SELECT user_id FROM assignment_members WHERE assignment_id = ? ORDER BY user_id",
        (assignment_id,),
    )
    return [int(row["user_id"]) for row in rows]


def sync_assignment_members(
    assignment_id: int,
    member_ids: list[int],
    actor_user_id: int | None,
    notes: str = "",
) -> None:
    clean_ids = sorted({int(member_id) for member_id in member_ids})
    before = {"member_ids": assignment_member_ids(assignment_id)}

    with get_conn() as conn:
        db_execute(
            conn,
            "DELETE FROM assignment_members WHERE assignment_id = ?",
            (assignment_id,),
        )
        db_execute_many(
            conn,
            """
            INSERT INTO assignment_members
                (assignment_id, user_id, member_role)
            VALUES (?, ?, ?)
            """,
            [(assignment_id, member_id, "miembro") for member_id in clean_ids],
        )

    after = {"member_ids": assignment_member_ids(assignment_id)}
    audit_event(
        "sync_members",
        "assignment",
        assignment_id,
        before=before,
        after=after,
        notes=notes,
        actor_user_id=actor_user_id,
    )


def assignment_progress_entry_count(assignment_id: int) -> int:
    row = fetch_one(
        "SELECT COUNT(*) AS total FROM progress_entries WHERE assignment_id = ?",
        (assignment_id,),
    )
    return int(row["total"]) if row else 0


def delete_assignment(
    assignment_id: int,
    actor_user_id: int | None,
    notes: str = "",
) -> None:
    before = assignment_snapshot(assignment_id)
    before["member_ids"] = assignment_member_ids(assignment_id)
    before["progress_entry_count"] = assignment_progress_entry_count(assignment_id)
    audit_event(
        "delete",
        "assignment",
        assignment_id,
        before=before,
        after={},
        notes=notes,
        actor_user_id=actor_user_id,
    )
    with get_conn() as conn:
        db_execute(
            conn,
            "DELETE FROM progress_entries WHERE assignment_id = ?",
            (assignment_id,),
        )
        db_execute(
            conn,
            "DELETE FROM assignment_members WHERE assignment_id = ?",
            (assignment_id,),
        )
        db_execute(
            conn,
            "DELETE FROM assignment_status_history WHERE assignment_id = ?",
            (assignment_id,),
        )
        db_execute(conn, "DELETE FROM assignments WHERE id = ?", (assignment_id,))


def priority_styler(df: pd.DataFrame):
    priority_columns = [column for column in ("Prioridad", "Priority", t("priority")) if column in df.columns]
    if df.empty or not priority_columns:
        return df
    priority_column = priority_columns[0]

    def style_row(row: pd.Series) -> list[str]:
        priority = str(row.get(priority_column, "")).lower()
        style = PRIORITY_CELL_STYLES.get(priority, "")
        return [style if column == priority_column else "" for column in row.index]

    return df.style.apply(style_row, axis=1)


def parse_date_value(value: object, fallback: date) -> date:
    if value is None or str(value).strip() == "":
        return fallback
    try:
        return datetime.fromisoformat(str(value)).date()
    except ValueError:
        parsed = pd.to_datetime(value, errors="coerce")
        if pd.isna(parsed):
            return fallback
        return parsed.date()


def business_days_between(start: date, end: date) -> int:
    if end < start:
        return 0
    days = pd.date_range(start=start, end=end, freq="B")
    return int(len(days))


def month_bounds(anchor: date) -> tuple[date, date]:
    start = anchor.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1, day=1)
    else:
        next_month = start.replace(month=start.month + 1, day=1)
    return start, next_month - timedelta(days=1)


def create_assignment(
    title: str,
    template_id: int,
    assigned_to: int,
    created_by: int,
    total_units: float,
    daily_capacity_minutes: float,
    priority: str,
    due_date: str | None,
    notes: str,
    is_group: bool = False,
    member_ids: list[int] | None = None,
    audit_notes: str = "Asignacion creada.",
) -> int:
    assignment_id = execute_returning_id(
        """
        INSERT INTO assignments
            (title, template_id, assigned_to, created_by, total_units,
             daily_capacity_minutes, priority, is_group, due_date, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title.strip(),
            int(template_id),
            int(assigned_to),
            int(created_by),
            float(total_units),
            float(daily_capacity_minutes),
            priority,
            1 if is_group else 0,
            due_date,
            notes.strip(),
        ),
    )

    if is_group:
        final_member_ids = sorted({int(assigned_to)} | {int(member) for member in (member_ids or [])})
        sync_assignment_members(
            assignment_id,
            final_member_ids,
            int(created_by),
            "Miembros asignados al crear asignacion grupal.",
        )

    audit_event(
        "create",
        "assignment",
        assignment_id,
        before={},
        after=assignment_snapshot(assignment_id),
        notes=audit_notes,
        actor_user_id=int(created_by),
    )
    execute(
        """
        INSERT INTO assignment_status_history
            (assignment_id, old_status, new_status, changed_by, notes)
        VALUES (?, ?, ?, ?, ?)
        """,
        (assignment_id, None, "activa", int(created_by), audit_notes),
    )
    return assignment_id


def render_notifications(df: pd.DataFrame, viewer_role: str) -> None:
    if df.empty:
        return

    today = date.today()
    alerts = []
    for row in df.itertuples():
        if row.status in ("terminada", "cancelada"):
            continue

        created = parse_date_value(row.created_at, today)
        due = parse_date_value(row.due_date, today) if row.due_date else None
        progress = float(row.progress_pct)

        if created >= today - timedelta(days=2) and progress == 0:
            alerts.append(
                (
                    "info",
                    f"Nueva asignacion: {row.title} para {row.responsable}."
                    if current_lang() == "es"
                    else f"New assignment: {row.title} for {row.responsable}.",
                )
            )

        if due:
            days_left = (due - today).days
            if days_left < 0:
                alerts.append(
                    (
                        "error",
                        f"Vencida: {row.title} debio terminar el {due.isoformat()} y va en {progress:.1f}%."
                        if current_lang() == "es"
                        else f"Overdue: {row.title} was due on {due.isoformat()} and is at {progress:.1f}%.",
                    )
                )
            elif days_left <= 2 and progress < 100:
                alerts.append(
                    (
                        "warning",
                        f"Por vencer: {row.title} termina el {due.isoformat()} y va en {progress:.1f}%."
                        if current_lang() == "es"
                        else f"Due soon: {row.title} is due on {due.isoformat()} and is at {progress:.1f}%.",
                    )
                )

        if float(row.expected_hours) > 0 and float(row.worked_hours) >= float(row.expected_hours) * 0.9 and progress < 100:
            alerts.append(
                (
                    "warning",
                    f"Tiempo casi agotado: {row.title} lleva {row.worked_hours:.1f}h de {row.expected_hours:.1f}h estimadas."
                    if current_lang() == "es"
                    else f"Time almost used up: {row.title} has {row.worked_hours:.1f}h reported out of {row.expected_hours:.1f}h estimated.",
                )
            )

    if not alerts:
        return

    st.subheader("Avisos" if current_lang() == "es" else "Alerts")
    max_alerts = 8 if viewer_role in ("admin", "jefe") else 5
    for level, message in alerts[:max_alerts]:
        if level == "error":
            st.error(message)
        elif level == "warning":
            st.warning(message)
        else:
            st.info(message)


def monthly_projection_df(anchor: date, user_filter: int | None = None) -> pd.DataFrame:
    start, end = month_bounds(anchor)
    today = min(date.today(), end)
    progress_df = period_progress_df(start, today, user_filter)
    total_business_days = max(business_days_between(start, end), 1)
    elapsed_business_days = max(business_days_between(start, today), 1)

    if progress_df.empty:
        return pd.DataFrame(
            columns=[
                "Responsable",
                "Unidades actuales",
                "Horas actuales",
                "Promedio diario",
                "Proyeccion mensual",
                "Dias habiles mes",
            ]
        )

    grouped = progress_df.groupby("Responsable", as_index=False).agg(
        {
            "Unidades": "sum",
            "Minutos": "sum",
        }
    )
    grouped["Horas actuales"] = grouped["Minutos"] / 60
    grouped["Promedio diario"] = grouped["Unidades"] / elapsed_business_days
    grouped["Proyeccion mensual"] = grouped["Promedio diario"] * total_business_days
    grouped["Dias habiles mes"] = total_business_days
    grouped = grouped.rename(columns={"Unidades": "Unidades actuales"})
    return grouped[
        [
            "Responsable",
            "Unidades actuales",
            "Horas actuales",
            "Promedio diario",
            "Proyeccion mensual",
            "Dias habiles mes",
        ]
    ]


def render_monthly_projection(anchor: date, user_filter: int | None = None) -> None:
    projection = monthly_projection_df(anchor, user_filter)
    start, end = month_bounds(anchor)
    st.caption(
        f"Mes proyectado: {start.isoformat()} a {end.isoformat()}"
        if current_lang() == "es"
        else f"Projected month: {start.isoformat()} to {end.isoformat()}"
    )

    if projection.empty:
        st.info(
            "Todavia no hay avances este mes para proyectar."
            if current_lang() == "es"
            else "There is no progress this month to project yet."
        )
        return

    projection_display = projection.rename(
        columns={
            "Responsable": t("responsible"),
            "Unidades actuales": "Current units" if current_lang() == "en" else "Unidades actuales",
            "Horas actuales": "Current hours" if current_lang() == "en" else "Horas actuales",
            "Promedio diario": "Daily average" if current_lang() == "en" else "Promedio diario",
            "Proyeccion mensual": "Monthly projection" if current_lang() == "en" else "Proyeccion mensual",
            "Dias habiles mes": "Business days" if current_lang() == "en" else "Dias habiles mes",
        }
    )
    current_hours_col = "Current hours" if current_lang() == "en" else "Horas actuales"
    daily_avg_col = "Daily average" if current_lang() == "en" else "Promedio diario"
    monthly_projection_col = (
        "Monthly projection" if current_lang() == "en" else "Proyeccion mensual"
    )
    st.dataframe(
        projection_display,
        use_container_width=True,
        hide_index=True,
        column_config={
            current_hours_col: st.column_config.NumberColumn(format="%.2f"),
            daily_avg_col: st.column_config.NumberColumn(format="%.2f"),
            monthly_projection_col: st.column_config.NumberColumn(format="%.2f"),
        },
    )
    fig = px.bar(
        projection,
        x="Responsable",
        y=["Unidades actuales", "Proyeccion mensual"],
        barmode="group",
        labels={
            "value": "Units" if current_lang() == "en" else "Unidades",
            "variable": "Indicator" if current_lang() == "en" else "Indicador",
        },
    )
    fig.update_layout(
        margin=dict(l=0, r=0, t=10, b=0),
        yaxis_title="Units" if current_lang() == "en" else "Unidades",
    )
    st.plotly_chart(fig, use_container_width=True)


def render_estimated_vs_actual(df: pd.DataFrame) -> None:
    if df.empty:
        return

    chart_df = df[~df["status"].isin(["cancelada"])].copy()
    if chart_df.empty:
        return

    chart_df["label"] = chart_df["title"] + " - " + chart_df["responsable"]
    chart_df = chart_df.sort_values("expected_hours", ascending=True).tail(18)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=chart_df["label"],
            x=chart_df["expected_hours"],
            orientation="h",
            name="Tiempo estimado" if current_lang() == "es" else "Estimated time",
            marker_color="#d8d2c4",
            opacity=0.75,
            hovertemplate=(
                "%{y}<br>Estimado: %{x:.2f} h<extra></extra>"
                if current_lang() == "es"
                else "%{y}<br>Estimated: %{x:.2f} h<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Bar(
            y=chart_df["label"],
            x=chart_df["worked_hours"],
            orientation="h",
            name="Tiempo real reportado" if current_lang() == "es" else "Reported actual time",
            marker_color="#d71920",
            hovertemplate=(
                "%{y}<br>Real reportado: %{x:.2f} h<extra></extra>"
                if current_lang() == "es"
                else "%{y}<br>Reported actual: %{x:.2f} h<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        barmode="overlay",
        height=max(360, 34 * len(chart_df)),
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis_title="Horas" if current_lang() == "es" else "Hours",
        yaxis_title="",
        legend_title="",
    )
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, use_container_width=True)


def authenticate(username: str, password: str) -> sqlite3.Row | None:
    user = fetch_one(
        """
        SELECT * FROM users
        WHERE lower(username) = lower(?) AND is_active = 1
        """,
        (username.strip(),),
    )
    if user and verify_password(password, user["password_hash"]):
        return user
    return None


def current_user() -> dict | None:
    return st.session_state.get("user")


def require_roles(*roles: str) -> bool:
    user = current_user()
    return bool(user and user["role"] in roles)


def assignment_metrics_df(user_filter: int | None = None) -> pd.DataFrame:
    params: tuple = ()
    where = ""
    if user_filter is not None:
        where = """
        WHERE a.assigned_to = ?
           OR EXISTS (
                SELECT 1
                FROM assignment_members am_filter
                WHERE am_filter.assignment_id = a.id
                  AND am_filter.user_id = ?
           )
        """
        params = (user_filter, user_filter)

    df = query_df(
        f"""
        SELECT
            a.id,
            a.title,
            a.total_units,
            a.daily_capacity_minutes,
            a.priority,
            a.is_group,
            a.status,
            a.due_date,
            a.created_at,
            a.completed_at,
            owner.full_name AS responsable_lider,
            owner.username AS usuario_lider,
            CASE
                WHEN a.is_group = 1 THEN 'Equipo: ' || COALESCE(ms.members, owner.full_name)
                ELSE owner.full_name
            END AS responsable,
            CASE
                WHEN a.is_group = 1 THEN COALESCE(ms.usernames, owner.username)
                ELSE owner.username
            END AS usuario,
            COALESCE(ms.member_count, 0) AS member_count,
            COALESCE(ms.members, '') AS members,
            t.name AS actividad,
            t.name_en AS actividad_en,
            t.unit_name,
            t.unit_name_en,
            t.notes AS actividad_notas,
            t.notes_en AS actividad_notas_en,
            t.setup_minutes,
            t.minutes_per_unit,
            t.difficulty_factor,
            COALESCE(ps.units_done, 0) AS units_done,
            COALESCE(ps.minutes_worked, 0) AS minutes_worked,
            ps.ultimo_bloqueo AS ultimo_bloqueo
        FROM assignments a
        JOIN users owner ON owner.id = a.assigned_to
        JOIN activity_templates t ON t.id = a.template_id
        LEFT JOIN (
            SELECT
                assignment_id,
                SUM(units_done) AS units_done,
                SUM(minutes_worked) AS minutes_worked,
                MAX(NULLIF(blocker, '')) AS ultimo_bloqueo
            FROM progress_entries
            GROUP BY assignment_id
        ) ps ON ps.assignment_id = a.id
        LEFT JOIN (
            SELECT
                am.assignment_id,
                GROUP_CONCAT(u.full_name, ', ') AS members,
                GROUP_CONCAT(u.username, ', ') AS usernames,
                COUNT(*) AS member_count
            FROM assignment_members am
            JOIN users u ON u.id = am.user_id
            GROUP BY am.assignment_id
        ) ms ON ms.assignment_id = a.id
        {where}
        ORDER BY
            CASE a.status
                WHEN 'activa' THEN 1
                WHEN 'en proceso' THEN 1
                WHEN 'bloqueada' THEN 2
                WHEN 'retrabajo' THEN 2
                WHEN 'enviada a revision' THEN 3
                WHEN 'aprobada' THEN 4
                WHEN 'terminada' THEN 5
                WHEN 'cancelada' THEN 6
                ELSE 7
            END,
            a.created_at DESC
        """,
        params,
    )

    if df.empty:
        return df

    if "actividad_en" in df.columns:
        df["actividad"] = [
            localized_text(es_value, en_value)
            for es_value, en_value in zip(df["actividad"], df["actividad_en"])
        ]
    if "unit_name_en" in df.columns:
        df["unit_name"] = [
            localized_text(es_value, en_value)
            for es_value, en_value in zip(df["unit_name"], df["unit_name_en"])
        ]

    df["expected_minutes"] = (
        df["setup_minutes"]
        + df["total_units"] * df["minutes_per_unit"] * df["difficulty_factor"]
    )
    df["remaining_units"] = (df["total_units"] - df["units_done"]).clip(lower=0)
    df["progress_pct"] = (df["units_done"] / df["total_units"] * 100).clip(
        lower=0, upper=100
    )
    df["expected_hours"] = df["expected_minutes"] / 60
    df["worked_hours"] = df["minutes_worked"] / 60
    df["expected_days"] = df["expected_minutes"] / df["daily_capacity_minutes"]
    df["estimated_remaining_minutes"] = (
        df["remaining_units"] * df["minutes_per_unit"] * df["difficulty_factor"]
    )
    df["estimated_remaining_hours"] = df["estimated_remaining_minutes"] / 60
    df["productivity_pct"] = 0.0
    worked_mask = df["minutes_worked"] > 0
    df.loc[worked_mask, "productivity_pct"] = (
        (
            df.loc[worked_mask, "units_done"]
            * df.loc[worked_mask, "minutes_per_unit"]
            * df.loc[worked_mask, "difficulty_factor"]
        )
        / df.loc[worked_mask, "minutes_worked"]
        * 100
    )
    df["is_late"] = False
    has_due = df["due_date"].notna() & (df["due_date"] != "")
    if has_due.any():
        due_dates = pd.to_datetime(df.loc[has_due, "due_date"], errors="coerce")
        df.loc[has_due, "is_late"] = (
            due_dates.dt.date < date.today()
        ) & ~df.loc[has_due, "status"].isin(["terminada", "cancelada"])
    return df


def week_start(value: date) -> date:
    return value - timedelta(days=value.weekday())


def period_bounds(period_type: str, anchor: date) -> tuple[date, date, str]:
    if period_type == "Semana":
        start = week_start(anchor)
        end = start + timedelta(days=6)
        connector = "to" if current_lang() == "en" else "a"
        label = f"{option_label('Semana')} {start.isoformat()} {connector} {end.isoformat()}"
        return start, end, label

    start = anchor.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1, day=1)
    else:
        next_month = start.replace(month=start.month + 1, day=1)
    end = next_month - timedelta(days=1)
    label = f"{option_label('Mes')} {start.strftime('%Y-%m')}"
    return start, end, label


def period_progress_df(start: date, end: date, user_filter: int | None = None) -> pd.DataFrame:
    where_user = ""
    params: list[object] = [start.isoformat(), end.isoformat()]
    if user_filter is not None:
        where_user = "AND p.user_id = ?"
        params.append(user_filter)

    activity_expr = "COALESCE(NULLIF(t.name_en, ''), t.name)" if current_lang() == "en" else "t.name"
    unit_expr = (
        "COALESCE(NULLIF(t.unit_name_en, ''), t.unit_name)"
        if current_lang() == "en"
        else "t.unit_name"
    )

    return query_df(
        f"""
        SELECT
            p.entry_date AS Fecha,
            u.full_name AS Responsable,
            u.username AS Usuario,
            a.title AS Asignacion,
            a.priority AS Prioridad,
            CASE WHEN a.is_group = 1 THEN 'grupal' ELSE 'individual' END AS Tipo_asignacion,
            {activity_expr} AS Actividad,
            {unit_expr} AS Unidad,
            p.units_done AS Unidades,
            p.minutes_worked AS Minutos,
            p.blocker AS Bloqueo,
            p.comment AS Comentario,
            p.created_at AS Registrado
        FROM progress_entries p
        JOIN users u ON u.id = p.user_id
        JOIN assignments a ON a.id = p.assignment_id
        JOIN activity_templates t ON t.id = a.template_id
        WHERE p.entry_date BETWEEN ? AND ?
        {where_user}
        ORDER BY p.entry_date, u.full_name, a.title
        """,
        tuple(params),
    )


def period_incidents_df(start: date, end: date, user_filter: int | None = None) -> pd.DataFrame:
    where_user = ""
    params: list[object] = [start.isoformat(), end.isoformat()]
    if user_filter is not None:
        where_user = "AND i.user_id = ?"
        params.append(user_filter)

    return query_df(
        f"""
        SELECT
            i.incident_date AS Fecha,
            u.full_name AS Responsable,
            u.username AS Usuario,
            i.incident_type AS Tipo,
            i.title AS Titulo,
            i.minutes AS Minutos,
            i.notes AS Notas,
            i.created_at AS Registrado
        FROM incidents i
        JOIN users u ON u.id = i.user_id
        WHERE i.incident_date BETWEEN ? AND ?
        {where_user}
        ORDER BY i.incident_date, u.full_name, i.incident_type
        """,
        tuple(params),
    )


def build_period_summary(progress_df: pd.DataFrame, incidents_df: pd.DataFrame) -> pd.DataFrame:
    people = set()
    if not progress_df.empty:
        people.update(progress_df["Responsable"].dropna().unique())
    if not incidents_df.empty:
        people.update(incidents_df["Responsable"].dropna().unique())

    rows = []
    for person in sorted(people):
        person_progress = progress_df[progress_df["Responsable"] == person] if not progress_df.empty else pd.DataFrame()
        person_incidents = incidents_df[incidents_df["Responsable"] == person] if not incidents_df.empty else pd.DataFrame()

        work_minutes = float(person_progress["Minutos"].sum()) if not person_progress.empty else 0.0
        units_done = float(person_progress["Unidades"].sum()) if not person_progress.empty else 0.0
        incident_minutes = float(person_incidents["Minutos"].sum()) if not person_incidents.empty else 0.0
        meeting_minutes = (
            float(person_incidents[person_incidents["Tipo"] == "meeting"]["Minutos"].sum())
            if not person_incidents.empty
            else 0.0
        )
        training_minutes = (
            float(person_incidents[person_incidents["Tipo"] == "capacitacion"]["Minutos"].sum())
            if not person_incidents.empty
            else 0.0
        )

        rows.append(
            {
                "Responsable": person,
                "Unidades": units_done,
                "Horas productivas": work_minutes / 60,
                "Horas incidentes": incident_minutes / 60,
                "Horas meetings": meeting_minutes / 60,
                "Horas capacitacion": training_minutes / 60,
                "Horas reportadas": (work_minutes + incident_minutes) / 60,
            }
        )

    return pd.DataFrame(rows)


def render_weekly_timeline(start: date, end: date, user_filter: int | None = None) -> None:
    assignments = assignment_metrics_df(user_filter)
    if assignments.empty:
        st.info(
            "No hay asignaciones para mostrar en la semana."
            if current_lang() == "es"
            else "There are no assignments to show this week."
        )
        return

    rows = []
    for item in assignments.itertuples():
        if item.status == "cancelada":
            continue

        created = parse_date_value(item.created_at, start)
        due = parse_date_value(item.due_date, end) if item.due_date else end
        completed = parse_date_value(item.completed_at, end) if item.completed_at else None

        natural_end = completed if item.status == "terminada" and completed else due
        bar_start = max(created, start)
        bar_end = min(natural_end, end)
        if bar_end < start or bar_start > end:
            continue
        if bar_end < bar_start:
            bar_end = bar_start

        assignment_label = f"{item.title} - {item.responsable}"
        rows.append(
            {
                "Asignacion": assignment_label,
                "Inicio": datetime.combine(bar_start, datetime.min.time()),
                "Fin": datetime.combine(bar_end + timedelta(days=1), datetime.min.time()),
                "Prioridad": item.priority,
                "Estatus": item.status,
                "Avance": float(item.progress_pct),
                "Responsable": item.responsable,
                "Tipo": "grupal" if int(item.is_group) else "individual",
            }
        )

    if not rows:
        st.info(
            "No hay asignaciones activas dentro de esta semana."
            if current_lang() == "es"
            else "There are no active assignments inside this week."
        )
        return

    timeline_df = pd.DataFrame(rows)
    timeline_df = localize_option_values(timeline_df)
    fig = px.timeline(
        timeline_df,
        x_start="Inicio",
        x_end="Fin",
        y="Asignacion",
        color="Prioridad",
        hover_data=["Estatus", "Avance", "Responsable", "Tipo"],
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        height=max(360, 38 * len(timeline_df)),
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis_title=option_label("Semana"),
        yaxis_title="",
    )
    st.plotly_chart(fig, use_container_width=True)

    progress_df = period_progress_df(start, end, user_filter)
    if not progress_df.empty:
        daily = (
            progress_df.groupby(["Fecha", "Responsable"], as_index=False)["Unidades"].sum()
        )
        day_fig = px.bar(
            daily,
            x="Fecha",
            y="Unidades",
            color="Responsable",
            barmode="stack",
            labels={
                "Fecha": "Day" if current_lang() == "en" else "Dia",
                "Unidades": "Units" if current_lang() == "en" else "Unidades",
            },
        )
        day_fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(day_fig, use_container_width=True)


def render_login() -> None:
    st.selectbox(
        "Idioma / Language",
        options=list(LANGUAGES),
        format_func=lambda code: LANGUAGES[code],
        key="language",
    )
    st.title(t("app_title"))
    st.caption(t("app_caption"))

    with st.form("login_form"):
        username = st.text_input(t("user"))
        password = st.text_input(t("password"), type="password")
        submitted = st.form_submit_button(t("login"), use_container_width=True)

    if submitted:
        user = authenticate(username, password)
        if user:
            st.session_state.user = dict(user)
            st.rerun()
        else:
            st.error(t("bad_login"))


def render_sidebar() -> str:
    user = current_user()
    assert user is not None

    st.sidebar.title(t("app_title"))
    st.sidebar.caption(f"{user['full_name']} - {user['role']}")
    st.sidebar.selectbox(
        t("language"),
        options=list(LANGUAGES),
        format_func=lambda code: LANGUAGES[code],
        key="language",
    )

    menu = ["dashboard", "progress", "self_assign", "incidents", "reports"]
    if user["role"] in ("admin", "jefe"):
        menu.extend(["assignments", "catalog", "audit"])
    if user["role"] == "admin":
        menu.append("users")

    selected = st.sidebar.radio(
        t("menu"),
        menu,
        label_visibility="collapsed",
        format_func=lambda key: t(f"menu.{key}"),
    )
    if st.sidebar.button(t("logout"), use_container_width=True):
        st.session_state.clear()
        st.rerun()
    return selected


def render_dashboard() -> None:
    user = current_user()
    assert user is not None

    st.title(t("dashboard"))
    user_filter = user["id"] if user["role"] == "usuario" else None
    df = assignment_metrics_df(user_filter)

    if df.empty:
        st.warning(t("no_assignments_yet"))
        return

    active = df[~df["status"].isin(["terminada", "cancelada"])]
    done = df[df["status"] == "terminada"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(t("open_assignments"), len(active))
    col2.metric(t("completed"), len(done))
    col3.metric(t("avg_progress"), f"{df['progress_pct'].mean():.1f}%")
    col4.metric(t("late"), int(df["is_late"].sum()))

    render_notifications(df, user["role"])

    st.subheader(t("weekly_timeline"))
    week_anchor = st.date_input(t("weekly_timeline"), value=date.today(), key="dashboard_week")
    week_start_date, week_end_date, week_label = period_bounds("Semana", week_anchor)
    st.caption(week_label)
    render_weekly_timeline(week_start_date, week_end_date, user_filter)

    st.subheader(t("monthly_projection"))
    projection_anchor = st.date_input(t("monthly_projection"), value=date.today(), key="dashboard_month")
    render_monthly_projection(projection_anchor, user_filter)

    st.subheader(t("assignment_progress"))
    chart_df = df[["title", "responsable", "progress_pct", "status"]].copy()
    chart_df["asignacion"] = chart_df["title"] + " - " + chart_df["responsable"]
    fig = px.bar(
        chart_df,
        x="progress_pct",
        y="asignacion",
        color="status",
        orientation="h",
        range_x=[0, 100],
        labels={"progress_pct": f"{t('progress')} %", "asignacion": ""},
    )
    fig.update_layout(height=max(360, 34 * len(chart_df)), margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.subheader(t("estimated_vs_actual"))
    render_estimated_vs_actual(df)

    st.subheader(t("detail"))
    progress_col = f"{t('progress')} %"
    expected_col = "Estimated h" if current_lang() == "en" else "Horas est."
    worked_col = "Reported h" if current_lang() == "en" else "Horas reales"
    remaining_hours_col = (
        "Estimated remaining h" if current_lang() == "en" else "Horas pendientes est."
    )
    productivity_col = f"{'Productivity' if current_lang() == 'en' else 'Productividad'} %"
    display = df[
        [
            "title",
            "responsable",
            "actividad",
            "unit_name",
            "total_units",
            "units_done",
            "remaining_units",
            "progress_pct",
            "expected_hours",
            "worked_hours",
            "estimated_remaining_hours",
            "productivity_pct",
            "priority",
            "status",
            "due_date",
            "ultimo_bloqueo",
        ]
    ].rename(
        columns={
            "title": t("assignment"),
            "responsable": t("responsible"),
            "actividad": t("activity"),
            "unit_name": "Unit" if current_lang() == "en" else "Unidad",
            "total_units": "Total",
            "units_done": "Done" if current_lang() == "en" else "Hecho",
            "remaining_units": t("pending"),
            "progress_pct": progress_col,
            "expected_hours": expected_col,
            "worked_hours": worked_col,
            "estimated_remaining_hours": remaining_hours_col,
            "productivity_pct": productivity_col,
            "priority": t("priority"),
            "status": t("status"),
            "due_date": t("due_date"),
            "ultimo_bloqueo": "Blocker" if current_lang() == "en" else "Bloqueo",
        }
    )
    display = localize_option_values(display)
    st.dataframe(
        priority_styler(display),
        use_container_width=True,
        hide_index=True,
        column_config={
            progress_col: st.column_config.ProgressColumn(
                progress_col,
                min_value=0,
                max_value=100,
                format="%.1f%%",
            ),
            expected_col: st.column_config.NumberColumn(format="%.2f"),
            worked_col: st.column_config.NumberColumn(format="%.2f"),
            remaining_hours_col: st.column_config.NumberColumn(format="%.2f"),
            productivity_col: st.column_config.NumberColumn(format="%.1f%%"),
        },
    )

    export_df = display.copy()
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="dashboard")
    st.download_button(
        t("download_excel"),
        buffer.getvalue(),
        file_name=f"dashboard_actividades_{date.today().isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_progress() -> None:
    user = current_user()
    assert user is not None

    st.title(t("my_progress"))
    assignments = assignment_metrics_df(user["id"])

    if assignments.empty:
        st.warning(t("no_my_assignments"))
        return

    render_notifications(assignments, user["role"])

    open_assignments = assignments[
        ~assignments["status"].isin(["terminada", "cancelada"])
    ]
    if open_assignments.empty:
        st.success(t("no_open_assignments"))
    else:
        labels = {
            int(row.id): f"{row.title} - {row.units_done:g}/{row.total_units:g} {row.unit_name} ({row.progress_pct:.1f}%)"
            for row in open_assignments.itertuples()
        }
        selected_id = st.selectbox(
            t("assignment"),
            options=list(labels.keys()),
            format_func=lambda assignment_id: labels[assignment_id],
        )
        selected = open_assignments[open_assignments["id"] == selected_id].iloc[0]

        col1, col2, col3 = st.columns(3)
        col1.metric(t("progress"), f"{selected['progress_pct']:.1f}%")
        col2.metric(t("pending"), f"{selected['remaining_units']:g} {selected['unit_name']}")
        col3.metric(t("remaining_time"), f"{selected['estimated_remaining_hours']:.1f} h")

        with st.form("progress_form", clear_on_submit=True):
            entry_date = st.date_input(t("date"), value=date.today())
            units_done = st.number_input(
                f"{selected['unit_name']} {'completed' if current_lang() == 'en' else 'terminados'}",
                min_value=0.0,
                max_value=float(selected["remaining_units"]),
                step=1.0,
            )
            minutes_worked = st.number_input(
                t("minutes_worked"),
                min_value=0.0,
                step=15.0,
                value=0.0,
            )
            blocker = st.text_input(t("blocker_reason"))
            comment = st.text_area(t("comment"))
            submitted = st.form_submit_button(t("save_progress"), use_container_width=True)

        if submitted:
            if units_done <= 0 and minutes_worked <= 0 and not blocker.strip():
                st.error(t("progress_required"))
            else:
                progress_id = execute_returning_id(
                    """
                    INSERT INTO progress_entries
                        (assignment_id, user_id, entry_date, units_done, minutes_worked, blocker, comment)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(selected_id),
                        int(user["id"]),
                        entry_date.isoformat(),
                        float(units_done),
                        float(minutes_worked),
                        blocker.strip(),
                        comment.strip(),
                    ),
                )
                audit_event(
                    "create",
                    "progress_entry",
                    progress_id,
                    before={},
                    after={
                        "assignment_id": int(selected_id),
                        "user_id": int(user["id"]),
                        "entry_date": entry_date.isoformat(),
                        "units_done": float(units_done),
                        "minutes_worked": float(minutes_worked),
                        "blocker": blocker.strip(),
                        "comment": comment.strip(),
                    },
                    notes="Avance registrado.",
                    actor_user_id=int(user["id"]),
                )
                refreshed = assignment_metrics_df(user["id"])
                row = refreshed[refreshed["id"] == selected_id].iloc[0]
                if row["progress_pct"] >= 100:
                    set_assignment_status(
                        int(selected_id),
                        "terminada",
                        int(user["id"]),
                        "Terminada automaticamente al llegar a 100%.",
                    )
                elif blocker.strip():
                    set_assignment_status(
                        int(selected_id),
                        "bloqueada",
                        int(user["id"]),
                        blocker.strip(),
                    )
                else:
                    set_assignment_status(
                        int(selected_id),
                        "en proceso",
                        int(user["id"]),
                        "Avance registrado.",
                    )
                st.success(t("progress_saved"))
                st.rerun()

    st.subheader(t("history"))
    history = query_df(
        """
        SELECT
            p.entry_date AS Fecha,
            a.title AS Asignacion,
            p.units_done AS Unidades,
            p.minutes_worked AS Minutos,
            p.blocker AS Bloqueo,
            p.comment AS Comentario,
            p.created_at AS Registro
        FROM progress_entries p
        JOIN assignments a ON a.id = p.assignment_id
        WHERE p.user_id = ?
        ORDER BY p.entry_date DESC, p.created_at DESC
        """,
        (int(user["id"]),),
    )
    st.dataframe(history, use_container_width=True, hide_index=True)


def render_assignments() -> None:
    user = current_user()
    assert user is not None

    st.title(t("assignments"))
    if not require_roles("admin", "jefe"):
        st.error(t("no_permission"))
        return

    users = fetch_all(
        "SELECT id, full_name, username FROM users WHERE is_active = 1 ORDER BY full_name"
    )
    templates = fetch_all(
        """
        SELECT id, name, name_en, unit_name, unit_name_en, setup_minutes, minutes_per_unit, difficulty_factor
        FROM activity_templates
        WHERE active = 1
        ORDER BY name
        """
    )

    if not users or not templates:
        st.warning(t("need_users_templates"))
        return

    user_options = {
        int(row["id"]): f"{row['full_name']} ({row['username']})" for row in users
    }
    template_options = {
        int(row["id"]): localized_template_label(row) for row in templates
    }

    title = st.text_input(t("assignment_title"), key="create_assignment_title")
    template_id = st.selectbox(
        t("activity"),
        options=list(template_options),
        format_func=template_options.get,
        key="create_assignment_template",
    )
    assigned_to = st.selectbox(
        t("responsible"),
        options=list(user_options),
        format_func=user_options.get,
        key="create_assignment_responsible",
    )
    is_group = st.checkbox(t("group_assignment"), key="create_assignment_is_group")
    group_members = []
    if is_group:
        group_members = st.multiselect(
            t("group_members"),
            options=list(user_options),
            default=[assigned_to],
            format_func=user_options.get,
            key=f"create_assignment_group_members_{assigned_to}",
        )
    total_units = st.number_input(
        t("total_quantity"),
        min_value=1.0,
        step=1.0,
        key="create_assignment_total_units",
    )
    daily_hours = st.number_input(
        t("effective_hours"),
        min_value=1.0,
        max_value=12.0,
        value=7.0,
        step=0.5,
        key="create_assignment_daily_hours",
    )
    priority = st.selectbox(
        t("priority"),
        PRIORITIES,
        format_func=option_label,
        key="create_assignment_priority",
    )
    has_due_date = st.checkbox(t("use_due_date"), key="create_assignment_has_due")
    due_date_value = st.date_input(
        t("due_date"),
        value=date.today(),
        key="create_assignment_due_date",
    )
    due_date = due_date_value if has_due_date else None
    notes = st.text_area(t("notes"), key="create_assignment_notes")
    submitted = st.button(
        t("create_assignment"),
        type="primary",
        use_container_width=True,
        key="create_assignment_submit",
    )

    if submitted:
        if not title.strip():
            st.error(t("write_title"))
        else:
            final_member_ids = sorted(
                {int(assigned_to)} | {int(member) for member in group_members}
            )
            if is_group and not final_member_ids:
                st.error(t("group_members"))
                return

            create_assignment(
                title=title.strip(),
                template_id=int(template_id),
                assigned_to=int(assigned_to),
                created_by=int(user["id"]),
                total_units=float(total_units),
                daily_capacity_minutes=float(daily_hours) * 60,
                priority=priority,
                due_date=due_date.isoformat() if due_date else None,
                notes=notes.strip(),
                is_group=is_group,
                member_ids=final_member_ids,
                audit_notes="Asignacion creada.",
            )
            st.success(t("assignment_created"))
            st.rerun()

    st.subheader(t("current_assignments"))
    df = assignment_metrics_df()
    if df.empty:
        st.info(t("no_created_assignments"))
        return

    display_df = df[
        [
            "id",
            "title",
            "responsable",
            "actividad",
            "is_group",
            "members",
            "total_units",
            "units_done",
            "progress_pct",
            "expected_hours",
            "status",
            "priority",
            "due_date",
        ]
    ].copy()
    display_df["Tipo"] = display_df["is_group"].map(
        lambda value: "grupal" if int(value) else "individual"
    )
    type_col = t("type")
    progress_col = f"{t('progress')} %"
    expected_col = "Estimated h" if current_lang() == "en" else "Horas est."
    display_df = display_df.rename(
        columns={
            "id": "ID",
            "Tipo": type_col,
            "title": t("assignment"),
            "responsable": t("responsible"),
            "actividad": t("activity"),
            "members": "Members" if current_lang() == "en" else "Miembros",
            "total_units": "Total",
            "units_done": "Done" if current_lang() == "en" else "Hecho",
            "progress_pct": progress_col,
            "expected_hours": expected_col,
            "status": t("status"),
            "priority": t("priority"),
            "due_date": t("due_date"),
        }
    )
    display_df = display_df[
        [
            "ID",
            t("assignment"),
            type_col,
            t("responsible"),
            "Members" if current_lang() == "en" else "Miembros",
            t("activity"),
            "Total",
            "Done" if current_lang() == "en" else "Hecho",
            progress_col,
            expected_col,
            t("status"),
            t("priority"),
            t("due_date"),
        ]
    ]
    open_display = display_df[~display_df[t("status")].isin(["terminada", "cancelada"])]
    historical_display = display_df[display_df[t("status")].isin(["terminada", "cancelada"])]
    open_display = localize_option_values(open_display)
    historical_display = localize_option_values(historical_display)
    open_action_df = df[~df["status"].isin(["terminada", "cancelada"])].copy()

    def assignment_action_label(assignment_id: int) -> str:
        row = df[df["id"] == assignment_id].iloc[0]
        return f"#{int(row['id'])} - {row['title']} [{option_label(row['status'])}]"

    tab_open, tab_history = st.tabs([t("open"), t("historical")])
    with tab_open:
        st.dataframe(priority_styler(open_display), use_container_width=True, hide_index=True)
    with tab_history:
        st.dataframe(priority_styler(historical_display), use_container_width=True, hide_index=True)

    with st.expander(t("edit_assignment")):
        selected_edit = st.selectbox(
            f"{t('assignment')} a editar" if current_lang() == "es" else "Assignment to edit",
            options=df["id"].tolist(),
            format_func=lambda assignment_id: df[df["id"] == assignment_id]["title"].iloc[0],
            key="edit_assignment_id",
        )
        current = assignment_snapshot(int(selected_edit))
        current_units_done = float(df[df["id"] == selected_edit]["units_done"].iloc[0])
        current_member_ids = assignment_member_ids(int(selected_edit))
        if not current_member_ids:
            current_member_ids = [int(current["assigned_to"])]

        edit_key = f"edit_assignment_{int(selected_edit)}"
        edit_title = st.text_input(
            t("title"),
            value=str(current["title"]),
            key=f"{edit_key}_title",
        )
        edit_template = st.selectbox(
            t("activity"),
            options=list(template_options),
            format_func=template_options.get,
            index=list(template_options).index(int(current["template_id"]))
            if int(current["template_id"]) in template_options
            else 0,
            key=f"{edit_key}_template",
        )
        edit_assigned_to = st.selectbox(
            t("responsible"),
            options=list(user_options),
            format_func=user_options.get,
            index=list(user_options).index(int(current["assigned_to"]))
            if int(current["assigned_to"]) in user_options
            else 0,
            key=f"{edit_key}_responsible",
        )
        edit_is_group = st.checkbox(
            t("group_assignment"),
            value=bool(current.get("is_group")),
            key=f"{edit_key}_is_group",
        )
        edit_group_members = []
        if edit_is_group:
            edit_group_members = st.multiselect(
                t("group_members"),
                options=list(user_options),
                default=[
                    member_id
                    for member_id in current_member_ids
                    if member_id in user_options
                ],
                format_func=user_options.get,
                key=f"{edit_key}_group_members",
            )
        edit_total_units = st.number_input(
            t("total_quantity"),
            min_value=1.0,
            step=1.0,
            value=float(current["total_units"]),
            key=f"{edit_key}_total_units",
        )
        edit_daily_hours = st.number_input(
            t("effective_hours"),
            min_value=1.0,
            max_value=12.0,
            value=float(current["daily_capacity_minutes"]) / 60,
            step=0.5,
            key=f"{edit_key}_daily_hours",
        )
        edit_priority = st.selectbox(
            t("priority"),
            PRIORITIES,
            format_func=option_label,
            index=PRIORITIES.index(current["priority"])
            if current["priority"] in PRIORITIES
            else 0,
            key=f"{edit_key}_priority",
        )
        edit_status = st.selectbox(
            t("status"),
            STATUSES,
            format_func=option_label,
            index=STATUSES.index(current["status"])
            if current["status"] in STATUSES
            else 0,
            key=f"{edit_key}_status",
        )
        edit_has_due = st.checkbox(
            t("use_due_date"),
            value=bool(current.get("due_date")),
            key=f"{edit_key}_due_checkbox",
        )
        edit_due_value = st.date_input(
            t("due_date"),
            value=parse_date_value(current.get("due_date"), date.today()),
            key=f"{edit_key}_due_date",
        )
        edit_notes = st.text_area(
            t("notes"),
            value=str(current["notes"] or ""),
            key=f"{edit_key}_notes",
        )
        edit_reason = st.text_input(
            "Motivo del cambio" if current_lang() == "es" else "Reason for change",
            key=f"{edit_key}_reason",
        )
        edit_submitted = st.button(
            t("save_changes"),
            type="primary",
            use_container_width=True,
            key=f"{edit_key}_save",
        )

        if edit_submitted:
            if not edit_title.strip():
                st.error("El titulo no puede quedar vacio." if current_lang() == "es" else "The title cannot be empty.")
            elif edit_total_units < current_units_done:
                st.error(
                    f"No puedes dejar total menor a lo ya capturado ({current_units_done:g})."
                    if current_lang() == "es"
                    else f"Total cannot be lower than what has already been captured ({current_units_done:g})."
                )
            else:
                edit_final_member_ids = sorted(
                    {int(edit_assigned_to)}
                    | {int(member) for member in edit_group_members}
                )
                if edit_is_group and not edit_final_member_ids:
                    st.error("Selecciona al menos un miembro del grupo." if current_lang() == "es" else "Select at least one group member.")
                    return

                before = assignment_snapshot(int(selected_edit))
                execute(
                    """
                    UPDATE assignments
                    SET title = ?,
                        template_id = ?,
                        assigned_to = ?,
                        total_units = ?,
                        daily_capacity_minutes = ?,
                        priority = ?,
                        is_group = ?,
                        due_date = ?,
                        notes = ?
                    WHERE id = ?
                    """,
                    (
                        edit_title.strip(),
                        int(edit_template),
                        int(edit_assigned_to),
                        float(edit_total_units),
                        float(edit_daily_hours) * 60,
                        edit_priority,
                        1 if edit_is_group else 0,
                        edit_due_value.isoformat() if edit_has_due else None,
                        edit_notes.strip(),
                        int(selected_edit),
                    ),
                )
                sync_assignment_members(
                    int(selected_edit),
                    edit_final_member_ids if edit_is_group else [],
                    int(user["id"]),
                    edit_reason.strip() or "Miembros actualizados desde edicion.",
                )
                if before.get("status") != edit_status:
                    set_assignment_status(
                        int(selected_edit),
                        edit_status,
                        int(user["id"]),
                        edit_reason.strip() or "Cambio manual desde edicion.",
                    )
                after = assignment_snapshot(int(selected_edit))
                audit_event(
                    "update",
                    "assignment",
                    int(selected_edit),
                    before=before,
                    after=after,
                    notes=edit_reason,
                    actor_user_id=int(user["id"]),
                )
                st.success("Asignacion actualizada." if current_lang() == "es" else "Assignment updated.")
                st.rerun()

    with st.expander("Cancelar abierta o borrar definitivamente" if current_lang() == "es" else "Cancel open assignment or permanently delete"):
        cancel_reason = st.text_input("Motivo" if current_lang() == "es" else "Reason", key="cancel_reason")
        st.markdown("**Cancelar**" if current_lang() == "es" else "**Cancel**")
        if open_action_df.empty:
            st.info(
                "No hay asignaciones abiertas para cancelar."
                if current_lang() == "es"
                else "There are no open assignments to cancel."
            )
        else:
            selected_cancel = st.selectbox(
                "Asignacion abierta" if current_lang() == "es" else "Open assignment",
                options=open_action_df["id"].tolist(),
                format_func=assignment_action_label,
                key="cancel_assignment_id",
            )
            confirm_cancel = st.checkbox(
                "Confirmo mandarla a historico como cancelada"
                if current_lang() == "es"
                else "I confirm sending it to history as cancelled",
                key="confirm_cancel_assignment",
            )
            if st.button(t("cancel_assignment"), type="primary"):
                if not confirm_cancel:
                    st.error(
                        "Marca la confirmacion para cancelar la asignacion."
                        if current_lang() == "es"
                        else "Check the confirmation box to cancel the assignment."
                    )
                else:
                    set_assignment_status(
                        int(selected_cancel),
                        "cancelada",
                        int(user["id"]),
                        cancel_reason.strip() or "Cancelada por asignacion incorrecta.",
                    )
                    st.success(
                        "Asignacion cancelada. Ya no aparece en abiertas; quedo en Historico."
                        if current_lang() == "es"
                        else "Assignment cancelled. It no longer appears in open assignments; it remains in History."
                    )
                    st.rerun()

        st.divider()
        st.markdown(
            "**Borrar definitivamente**"
            if current_lang() == "es"
            else "**Permanently delete**"
        )
        selected_delete = st.selectbox(
            "Asignacion a borrar" if current_lang() == "es" else "Assignment to delete",
            options=df["id"].tolist(),
            format_func=assignment_action_label,
            key="delete_assignment_id",
        )
        progress_entries_to_delete = assignment_progress_entry_count(int(selected_delete))
        st.caption(
            (
                f"Esto elimina la asignacion #{int(selected_delete)} y sus {progress_entries_to_delete} avances capturados. No quedara en abiertas ni en historico."
                if current_lang() == "es"
                else f"This removes assignment #{int(selected_delete)} and its {progress_entries_to_delete} progress entries. It will not remain in open assignments or history."
            )
        )
        confirm_delete = st.checkbox(
            "Confirmo borrar definitivamente esta asignacion"
            if current_lang() == "es"
            else "I confirm permanently deleting this assignment",
            key="confirm_delete_assignment",
        )
        if st.button(
            "Borrar definitivamente" if current_lang() == "es" else "Permanently delete",
            key="delete_assignment_button",
        ):
            if not confirm_delete:
                st.error(
                    "Marca la confirmacion para borrar definitivamente."
                    if current_lang() == "es"
                    else "Check the confirmation box to permanently delete."
                )
            else:
                delete_assignment(
                    int(selected_delete),
                    int(user["id"]),
                    cancel_reason.strip() or "Borrada definitivamente por asignacion incorrecta.",
                )
                st.success(
                    "Asignacion borrada definitivamente. Ya no queda en el sistema."
                    if current_lang() == "es"
                    else "Assignment permanently deleted. It no longer remains in the system."
                )
                st.rerun()

    with st.expander("Cambiar estatus de una asignacion" if current_lang() == "es" else "Change assignment status"):
        if not df.empty:
            selected = st.selectbox(
                t("assignment"),
                options=df["id"].tolist(),
                format_func=lambda assignment_id: df[df["id"] == assignment_id]["title"].iloc[0],
                key="status_assignment",
            )
            status = st.selectbox(t("new_status"), STATUSES, format_func=option_label)
            status_reason = st.text_input("Motivo del cambio de estatus" if current_lang() == "es" else "Reason for status change")
            if st.button("Actualizar estatus" if current_lang() == "es" else "Update status"):
                set_assignment_status(
                    int(selected),
                    status,
                    int(user["id"]),
                    status_reason.strip(),
                )
                st.success("Estatus actualizado." if current_lang() == "es" else "Status updated.")
                st.rerun()

    with st.expander("Historial de estatus" if current_lang() == "es" else "Status history"):
        history = query_df(
            """
            SELECT
                h.created_at AS Fecha,
                a.title AS Asignacion,
                u.full_name AS Cambio_por,
                h.old_status AS Estatus_anterior,
                h.new_status AS Estatus_nuevo,
                h.notes AS Motivo
            FROM assignment_status_history h
            JOIN assignments a ON a.id = h.assignment_id
            LEFT JOIN users u ON u.id = h.changed_by
            ORDER BY h.created_at DESC
            LIMIT 200
            """
        )
        st.dataframe(history, use_container_width=True, hide_index=True)


def render_self_assign() -> None:
    user = current_user()
    assert user is not None

    st.title(t("self_assign"))
    st.caption(t("self_assign_caption"))

    templates = fetch_all(
        """
        SELECT id, name, name_en, unit_name, unit_name_en, setup_minutes, minutes_per_unit, difficulty_factor, notes, notes_en
        FROM activity_templates
        WHERE active = 1
        ORDER BY name
        """
    )
    if not templates:
        st.warning("No hay actividades activas en el catalogo." if current_lang() == "es" else "There are no active catalog activities.")
        return

    template_options = {
        int(row["id"]): localized_template_label(row) for row in templates
    }

    with st.form("self_assign_form"):
        template_id = st.selectbox(
            t("catalog_activity"),
            options=list(template_options),
            format_func=template_options.get,
        )
        selected_template = next(row for row in templates if int(row["id"]) == int(template_id))
        selected_name = localized_text(selected_template["name"], selected_template["name_en"])
        selected_unit = localized_text(selected_template["unit_name"], selected_template["unit_name_en"])
        default_title = f"{selected_name} - {user['full_name']}"
        title = st.text_input(t("title"), value=default_title)
        total_units = st.number_input(
            f"{t('total_quantity')} ({selected_unit})",
            min_value=1.0,
            step=1.0,
        )
        daily_hours = st.number_input(
            t("effective_hours"),
            min_value=1.0,
            max_value=12.0,
            value=7.0,
            step=0.5,
        )
        priority = st.selectbox(
            t("priority"),
            PRIORITIES,
            index=PRIORITIES.index("normal"),
            format_func=option_label,
        )
        has_due_date = st.checkbox(t("use_due_date"))
        due_date_value = st.date_input(t("due_date"), value=date.today())
        notes = st.text_area(t("notes"))
        submitted = st.form_submit_button(t("self_assign_submit"), use_container_width=True)

    expected_minutes = (
        float(selected_template["setup_minutes"])
        + float(total_units)
        * float(selected_template["minutes_per_unit"])
        * float(selected_template["difficulty_factor"])
    )
    st.info(
        (
            f"Estimado: {expected_minutes / 60:.2f} horas "
            f"({expected_minutes / (daily_hours * 60):.2f} dias efectivos)."
        )
        if current_lang() == "es"
        else (
            f"Estimate: {expected_minutes / 60:.2f} hours "
            f"({expected_minutes / (daily_hours * 60):.2f} effective days)."
        )
    )

    if submitted:
        if not title.strip():
            st.error(t("write_title"))
        else:
            create_assignment(
                title=title.strip(),
                template_id=int(template_id),
                assigned_to=int(user["id"]),
                created_by=int(user["id"]),
                total_units=float(total_units),
                daily_capacity_minutes=float(daily_hours) * 60,
                priority=priority,
                due_date=due_date_value.isoformat() if has_due_date else None,
                notes=notes.strip(),
                is_group=False,
                member_ids=[],
                audit_notes="Autoasignacion desde catalogo.",
            )
            st.success(t("self_assigned"))
            st.rerun()

    st.subheader(t("open_assignments"))
    my_assignments = assignment_metrics_df(int(user["id"]))
    if my_assignments.empty:
        st.info(t("no_my_assignments"))
        return

    display = my_assignments[
        ~my_assignments["status"].isin(["terminada", "cancelada"])
    ][
        [
            "title",
            "actividad",
            "total_units",
            "units_done",
            "progress_pct",
            "expected_hours",
            "worked_hours",
            "priority",
            "status",
            "due_date",
        ]
    ].rename(
        columns={
            "title": t("assignment"),
            "actividad": t("activity"),
            "total_units": "Total",
            "units_done": "Done" if current_lang() == "en" else "Hecho",
            "progress_pct": f"{t('progress')} %",
            "expected_hours": "Estimated h" if current_lang() == "en" else "Horas est.",
            "worked_hours": "Reported h" if current_lang() == "en" else "Horas reales",
            "priority": t("priority"),
            "status": t("status"),
            "due_date": t("due_date"),
        }
    )
    display = localize_option_values(display)
    st.dataframe(priority_styler(display), use_container_width=True, hide_index=True)


def render_catalog() -> None:
    st.title(t("catalog"))
    if not require_roles("admin", "jefe"):
        st.error(t("no_permission"))
        return

    with st.form("template_form"):
        name = st.text_input(t("activity_es"))
        name_en = st.text_input(t("activity_en"))
        unit_name = st.text_input(t("unit_es"), value="SKU")
        unit_name_en = st.text_input(t("unit_en"), value="SKU")
        setup_minutes = st.number_input(t("setup_minutes"), min_value=0.0, step=5.0)
        minutes_per_unit = st.number_input(t("minutes_per_unit"), min_value=0.1, step=0.5, value=1.0)
        difficulty_factor = st.number_input(
            t("difficulty_factor"), min_value=0.1, max_value=5.0, step=0.1, value=1.0
        )
        notes = st.text_area(t("standard_notes_es"))
        notes_en = st.text_area(t("standard_notes_en"))
        submitted = st.form_submit_button(t("save_activity"), use_container_width=True)

    if submitted:
        if not name.strip() or not unit_name.strip():
            st.error(t("activity_required"))
        else:
            try:
                execute(
                    """
                    INSERT INTO activity_templates
                        (name, name_en, unit_name, unit_name_en, setup_minutes, minutes_per_unit, difficulty_factor, notes, notes_en)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name.strip(),
                        name_en.strip(),
                        unit_name.strip(),
                        unit_name_en.strip(),
                        float(setup_minutes),
                        float(minutes_per_unit),
                        float(difficulty_factor),
                        notes.strip(),
                        notes_en.strip(),
                    ),
                )
                st.success(t("activity_saved"))
                st.rerun()
            except DB_INTEGRITY_ERRORS:
                st.error(t("activity_exists"))

    df = query_df(
        """
        SELECT
            id AS ID,
            name AS 'Actividad ES',
            name_en AS 'Actividad EN',
            unit_name AS 'Unidad ES',
            unit_name_en AS 'Unidad EN',
            setup_minutes AS 'Minutos fijos',
            minutes_per_unit AS 'Minutos por unidad',
            difficulty_factor AS Factor,
            active AS Activa,
            notes AS 'Notas ES',
            notes_en AS 'Notas EN'
        FROM activity_templates
        ORDER BY active DESC, name
        """
    )
    display_df = df.rename(
        columns={
            "Actividad ES": "Activity ES" if current_lang() == "en" else "Actividad ES",
            "Actividad EN": "Activity EN" if current_lang() == "en" else "Actividad EN",
            "Unidad ES": "Unit ES" if current_lang() == "en" else "Unidad ES",
            "Unidad EN": "Unit EN" if current_lang() == "en" else "Unidad EN",
            "Minutos fijos": "Fixed minutes" if current_lang() == "en" else "Minutos fijos",
            "Minutos por unidad": "Minutes per unit" if current_lang() == "en" else "Minutos por unidad",
            "Factor": "Factor",
            "Activa": t("active"),
            "Notas ES": "Notes ES" if current_lang() == "en" else "Notas ES",
            "Notas EN": "Notes EN" if current_lang() == "en" else "Notas EN",
        }
    )
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    with st.expander(t("edit_activity")):
        if not df.empty:
            selected = st.selectbox(
                t("activity"),
                options=df["ID"].tolist(),
                format_func=lambda template_id: localized_text(
                    df[df["ID"] == template_id]["Actividad ES"].iloc[0],
                    df[df["ID"] == template_id]["Actividad EN"].iloc[0],
                ),
                key="edit_template_id",
            )
            row = df[df["ID"] == selected].iloc[0]

            with st.form("edit_template_form"):
                edit_name = st.text_input(t("activity_es"), value=str(row["Actividad ES"]))
                edit_name_en = st.text_input(t("activity_en"), value=str(row["Actividad EN"] or ""))
                edit_unit = st.text_input(t("unit_es"), value=str(row["Unidad ES"]))
                edit_unit_en = st.text_input(t("unit_en"), value=str(row["Unidad EN"] or ""))
                edit_setup = st.number_input(
                    t("setup_minutes"),
                    min_value=0.0,
                    step=5.0,
                    value=float(row["Minutos fijos"]),
                )
                edit_minutes = st.number_input(
                    t("minutes_per_unit"),
                    min_value=0.1,
                    step=0.5,
                    value=float(row["Minutos por unidad"]),
                )
                edit_factor = st.number_input(
                    t("difficulty_factor"),
                    min_value=0.1,
                    max_value=5.0,
                    step=0.1,
                    value=float(row["Factor"]),
                )
                edit_active = st.checkbox(t("active"), value=bool(row["Activa"]))
                edit_notes = st.text_area(t("standard_notes_es"), value=str(row["Notas ES"] or ""))
                edit_notes_en = st.text_area(t("standard_notes_en"), value=str(row["Notas EN"] or ""))
                edit_submitted = st.form_submit_button(t("save_changes"), use_container_width=True)

            if edit_submitted:
                if not edit_name.strip() or not edit_unit.strip():
                    st.error(t("activity_required"))
                else:
                    try:
                        execute(
                            """
                            UPDATE activity_templates
                            SET name = ?,
                                name_en = ?,
                                unit_name = ?,
                                unit_name_en = ?,
                                setup_minutes = ?,
                                minutes_per_unit = ?,
                                difficulty_factor = ?,
                                active = ?,
                                notes = ?,
                                notes_en = ?
                            WHERE id = ?
                            """,
                            (
                                edit_name.strip(),
                                edit_name_en.strip(),
                                edit_unit.strip(),
                                edit_unit_en.strip(),
                                float(edit_setup),
                                float(edit_minutes),
                                float(edit_factor),
                                1 if edit_active else 0,
                                edit_notes.strip(),
                                edit_notes_en.strip(),
                                int(selected),
                            ),
                        )
                        st.success(t("activity_updated"))
                        st.rerun()
                    except DB_INTEGRITY_ERRORS:
                        st.error(t("other_activity_exists"))


def render_incidents() -> None:
    user = current_user()
    assert user is not None

    st.title(t("incidents"))
    st.caption(t("incidents_caption"))

    target_user_id = int(user["id"])
    users = []
    if user["role"] in ("admin", "jefe"):
        users = fetch_all(
            "SELECT id, full_name, username FROM users WHERE is_active = 1 ORDER BY full_name"
        )
        user_options = {
            int(row["id"]): f"{row['full_name']} ({row['username']})" for row in users
        }
        target_user_id = st.selectbox(
            t("register_for"),
            options=list(user_options),
            format_func=user_options.get,
        )

    with st.form("incident_form", clear_on_submit=True):
        incident_date = st.date_input(t("date"), value=date.today())
        incident_type = st.selectbox(t("type"), INCIDENT_TYPES, format_func=option_label)
        title = st.text_input(
            t("title"),
            placeholder=(
                "Ej. Junta semanal, capacitacion BPM, reunion con compras"
                if current_lang() == "es"
                else "Ex. Weekly meeting, GMP training, purchasing meeting"
            ),
        )
        minutes = st.number_input(t("minutes"), min_value=0.0, step=15.0, value=30.0)
        notes = st.text_area(t("notes"))
        submitted = st.form_submit_button(t("save_incident"), use_container_width=True)

    if submitted:
        if minutes <= 0:
            st.error(t("minutes_required"))
        else:
            final_title = title.strip() or incident_type
            incident_id = execute_returning_id(
                """
                INSERT INTO incidents
                    (user_id, incident_date, incident_type, title, minutes, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    int(target_user_id),
                    incident_date.isoformat(),
                    incident_type,
                    final_title,
                    float(minutes),
                    notes.strip(),
                ),
            )
            audit_event(
                "create",
                "incident",
                incident_id,
                before={},
                after={
                    "user_id": int(target_user_id),
                    "incident_date": incident_date.isoformat(),
                    "incident_type": incident_type,
                    "title": final_title,
                    "minutes": float(minutes),
                    "notes": notes.strip(),
                },
                notes="Incidente registrado.",
                actor_user_id=int(user["id"]),
            )
            st.success(t("incident_saved"))
            st.rerun()

    st.subheader(t("last_incidents"))
    if user["role"] in ("admin", "jefe"):
        df = query_df(
            """
            SELECT
                i.incident_date AS Fecha,
                u.full_name AS Responsable,
                i.incident_type AS Tipo,
                i.title AS Titulo,
                i.minutes AS Minutos,
                i.notes AS Notas,
                i.created_at AS Registrado
            FROM incidents i
            JOIN users u ON u.id = i.user_id
            ORDER BY i.incident_date DESC, i.created_at DESC
            LIMIT 100
            """
        )
    else:
        df = query_df(
            """
            SELECT
                i.incident_date AS Fecha,
                u.full_name AS Responsable,
                i.incident_type AS Tipo,
                i.title AS Titulo,
                i.minutes AS Minutos,
                i.notes AS Notas,
                i.created_at AS Registrado
            FROM incidents i
            JOIN users u ON u.id = i.user_id
            WHERE i.user_id = ?
            ORDER BY i.incident_date DESC, i.created_at DESC
            LIMIT 100
            """,
            (int(user["id"]),),
        )
    st.dataframe(localize_option_values(df), use_container_width=True, hide_index=True)


def render_reports() -> None:
    user = current_user()
    assert user is not None

    st.title(t("reports"))
    st.caption(t("reports_caption"))

    col1, col2 = st.columns([1, 2])
    period_type = col1.selectbox(t("period"), ["Semana", "Mes"], format_func=option_label)
    anchor = col2.date_input(t("period_date"), value=date.today())
    start, end, label = period_bounds(period_type, anchor)

    user_filter = int(user["id"]) if user["role"] == "usuario" else None
    selected_label = t("all")
    if user["role"] in ("admin", "jefe"):
        users = fetch_all(
            "SELECT id, full_name, username FROM users WHERE is_active = 1 ORDER BY full_name"
        )
        options = {0: t("all")}
        options.update(
            {int(row["id"]): f"{row['full_name']} ({row['username']})" for row in users}
        )
        selected_user = st.selectbox(
            t("responsible"),
            options=list(options),
            format_func=options.get,
        )
        selected_label = options[selected_user]
        user_filter = None if selected_user == 0 else int(selected_user)

    st.info(f"{label} | {t('responsible')}: {selected_label}")

    if period_type == "Semana":
        st.subheader(t("weekly_timeline"))
        render_weekly_timeline(start, end, user_filter)
    else:
        st.subheader(t("monthly_projection"))
        render_monthly_projection(anchor, user_filter)

    progress_df = period_progress_df(start, end, user_filter)
    incidents_df = period_incidents_df(start, end, user_filter)
    summary_df = build_period_summary(progress_df, incidents_df)

    total_units = float(progress_df["Unidades"].sum()) if not progress_df.empty else 0.0
    productive_hours = float(progress_df["Minutos"].sum()) / 60 if not progress_df.empty else 0.0
    incident_hours = float(incidents_df["Minutos"].sum()) / 60 if not incidents_df.empty else 0.0
    meeting_hours = (
        float(incidents_df[incidents_df["Tipo"] == "meeting"]["Minutos"].sum()) / 60
        if not incidents_df.empty
        else 0.0
    )
    training_hours = (
        float(incidents_df[incidents_df["Tipo"] == "capacitacion"]["Minutos"].sum()) / 60
        if not incidents_df.empty
        else 0.0
    )

    metric1, metric2, metric3, metric4, metric5 = st.columns(5)
    metric1.metric("Units" if current_lang() == "en" else "Unidades", f"{total_units:g}")
    metric2.metric(t("productive_hours"), f"{productive_hours:.2f}")
    metric3.metric(t("incident_hours"), f"{incident_hours:.2f}")
    metric4.metric("Meetings", f"{meeting_hours:.2f} h")
    metric5.metric(t("training"), f"{training_hours:.2f} h")

    if not summary_df.empty:
        st.subheader(t("summary_by_owner"))
        summary_display = summary_df.rename(
            columns={
                "Responsable": t("responsible"),
                "Unidades": "Units" if current_lang() == "en" else "Unidades",
                "Horas productivas": t("productive_hours"),
                "Horas incidentes": t("incident_hours"),
                "Horas meetings": "Meeting hours" if current_lang() == "en" else "Horas meetings",
                "Horas capacitacion": "Training hours" if current_lang() == "en" else "Horas capacitacion",
                "Horas reportadas": "Reported hours" if current_lang() == "en" else "Horas reportadas",
            }
        )
        st.dataframe(
            summary_display,
            use_container_width=True,
            hide_index=True,
            column_config={
                t("productive_hours"): st.column_config.NumberColumn(format="%.2f"),
                t("incident_hours"): st.column_config.NumberColumn(format="%.2f"),
                "Meeting hours" if current_lang() == "en" else "Horas meetings": st.column_config.NumberColumn(format="%.2f"),
                "Training hours" if current_lang() == "en" else "Horas capacitacion": st.column_config.NumberColumn(format="%.2f"),
                "Reported hours" if current_lang() == "en" else "Horas reportadas": st.column_config.NumberColumn(format="%.2f"),
            },
        )

        chart_df = summary_df.melt(
            id_vars=["Responsable"],
            value_vars=["Horas productivas", "Horas incidentes"],
            var_name="Tipo",
            value_name="Horas",
        )
        if current_lang() == "en":
            chart_df["Tipo"] = chart_df["Tipo"].replace(
                {
                    "Horas productivas": "Productive hours",
                    "Horas incidentes": "Incident hours",
                }
            )
        fig = px.bar(
            chart_df,
            x="Responsable",
            y="Horas",
            color="Tipo",
            barmode="group",
            labels={
                "Horas": "Hours" if current_lang() == "en" else "Horas",
                "Responsable": "",
            },
        )
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No hay avances ni incidentes en este periodo." if current_lang() == "es" else "There is no progress or incidents in this period.")

    if not incidents_df.empty:
        st.subheader(t("incidents_by_type"))
        incident_chart = (
            incidents_df.groupby("Tipo", as_index=False)["Minutos"].sum()
        )
        incident_chart["Horas"] = incident_chart["Minutos"] / 60
        fig = px.bar(
            incident_chart,
            x="Tipo",
            y="Horas",
            color="Tipo",
            labels={"Horas": "Horas", "Tipo": ""},
        )
        fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, use_container_width=True)

    tab1, tab2 = st.tabs([t("progress"), t("incidents")])
    with tab1:
        st.dataframe(priority_styler(localize_option_values(progress_df)), use_container_width=True, hide_index=True)
    with tab2:
        st.dataframe(localize_option_values(incidents_df), use_container_width=True, hide_index=True)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_df.to_excel(writer, index=False, sheet_name="resumen")
        progress_df.to_excel(writer, index=False, sheet_name="avances")
        incidents_df.to_excel(writer, index=False, sheet_name="incidentes")

    safe_label = label.lower().replace(" ", "_").replace(":", "").replace("/", "-")
    st.download_button(
        t("download_report"),
        buffer.getvalue(),
        file_name=f"reporte_{safe_label}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_audit() -> None:
    user = current_user()
    assert user is not None

    st.title(t("menu.audit"))
    if not require_roles("admin", "jefe"):
        st.error(t("no_permission"))
        return

    start, end, label = period_bounds("Semana", date.today())
    col1, col2 = st.columns(2)
    start_date = col1.date_input("Desde" if current_lang() == "es" else "From", value=start)
    end_date = col2.date_input("Hasta" if current_lang() == "es" else "To", value=end)

    audit_df = query_df(
        """
        SELECT
            l.created_at AS Fecha,
            actor.full_name AS Usuario,
            l.event_type AS Evento,
            l.entity_type AS Entidad,
            l.entity_id AS ID_entidad,
            l.notes AS Notas,
            l.before_json AS Antes,
            l.after_json AS Despues
        FROM audit_log l
        LEFT JOIN users actor ON actor.id = l.actor_user_id
        WHERE date(l.created_at) BETWEEN ? AND ?
        ORDER BY l.created_at DESC
        LIMIT 500
        """,
        (start_date.isoformat(), end_date.isoformat()),
    )
    st.subheader("Bitacora de cambios" if current_lang() == "es" else "Change log")
    st.dataframe(audit_df, use_container_width=True, hide_index=True)

    status_df = query_df(
        """
        SELECT
            h.created_at AS Fecha,
            a.title AS Asignacion,
            u.full_name AS Usuario,
            h.old_status AS Estatus_anterior,
            h.new_status AS Estatus_nuevo,
            h.notes AS Motivo
        FROM assignment_status_history h
        JOIN assignments a ON a.id = h.assignment_id
        LEFT JOIN users u ON u.id = h.changed_by
        WHERE date(h.created_at) BETWEEN ? AND ?
        ORDER BY h.created_at DESC
        LIMIT 500
        """,
        (start_date.isoformat(), end_date.isoformat()),
    )
    st.subheader("Historial de estatus" if current_lang() == "es" else "Status history")
    st.dataframe(status_df, use_container_width=True, hide_index=True)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        audit_df.to_excel(writer, index=False, sheet_name="auditoria")
        status_df.to_excel(writer, index=False, sheet_name="estatus")

    st.download_button(
        "Descargar auditoria Excel" if current_lang() == "es" else "Download audit Excel",
        buffer.getvalue(),
        file_name=f"auditoria_{start_date.isoformat()}_{end_date.isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_users() -> None:
    st.title(t("menu.users"))
    if not require_roles("admin"):
        st.error(t("admin_only"))
        return

    with st.form("user_form"):
        username = st.text_input(t("user"))
        full_name = st.text_input("Nombre completo" if current_lang() == "es" else "Full name")
        role = st.selectbox("Rol" if current_lang() == "es" else "Role", ROLES)
        management_only = st.checkbox(
            "Solo visible para jefes/admin" if current_lang() == "es" else "Only visible to managers/admin",
            help=(
                "Usalo para directivos o jefes cuyas actividades no deben aparecer ante usuarios operativos."
                if current_lang() == "es"
                else "Use this for managers whose activities should not appear to operational users."
            ),
        )
        password = st.text_input("Contrasena temporal" if current_lang() == "es" else "Temporary password", type="password")
        submitted = st.form_submit_button("Crear usuario" if current_lang() == "es" else "Create user", use_container_width=True)

    if submitted:
        if not username.strip() or not full_name.strip() or not password:
            st.error("Completa usuario, nombre y contrasena." if current_lang() == "es" else "Complete user, name, and password.")
        else:
            try:
                new_user_id = execute_returning_id(
                    """
                    INSERT INTO users
                        (username, full_name, role, management_only, password_hash)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        username.strip(),
                        full_name.strip(),
                        role,
                        1 if management_only else 0,
                        hash_password(password),
                    ),
                )
                audit_event(
                    "create",
                    "user",
                    new_user_id,
                    before={},
                    after={
                        "username": username.strip(),
                        "full_name": full_name.strip(),
                        "role": role,
                        "management_only": 1 if management_only else 0,
                    },
                    notes="Usuario creado.",
                    actor_user_id=int(current_user()["id"]),
                )
                st.success("Usuario creado." if current_lang() == "es" else "User created.")
                st.rerun()
            except DB_INTEGRITY_ERRORS:
                st.error("Ese usuario ya existe." if current_lang() == "es" else "That user already exists.")

    df = query_df(
        """
        SELECT
            id AS ID,
            username AS Usuario,
            full_name AS Nombre,
            role AS Rol,
            management_only AS 'Solo jefes',
            is_active AS Activo,
            created_at AS Creado
        FROM users
        ORDER BY is_active DESC, full_name
        """
    )
    st.dataframe(localize_option_values(df), use_container_width=True, hide_index=True)

    with st.expander("Cambiar contrasena o activar usuario" if current_lang() == "es" else "Change password or activate user"):
        if not df.empty:
            selected = st.selectbox(
                t("user"),
                options=df["ID"].tolist(),
                format_func=lambda user_id: df[df["ID"] == user_id]["Usuario"].iloc[0],
            )
            new_password = st.text_input("Nueva contrasena" if current_lang() == "es" else "New password", type="password")
            active = st.toggle(t("active"), value=bool(df[df["ID"] == selected]["Activo"].iloc[0]))
            selected_management_only = st.checkbox(
                "Solo visible para jefes/admin" if current_lang() == "es" else "Only visible to managers/admin",
                value=bool(df[df["ID"] == selected]["Solo jefes"].iloc[0]),
            )
            if st.button("Guardar cambios de usuario" if current_lang() == "es" else "Save user changes"):
                before_user = row_to_dict(
                    fetch_one(
                        """
                        SELECT id, username, full_name, role, management_only, is_active
                        FROM users
                        WHERE id = ?
                        """,
                        (int(selected),),
                    )
                )
                execute(
                    "UPDATE users SET is_active = ?, management_only = ? WHERE id = ?",
                    (
                        1 if active else 0,
                        1 if selected_management_only else 0,
                        int(selected),
                    ),
                )
                if new_password:
                    execute(
                        "UPDATE users SET password_hash = ? WHERE id = ?",
                        (hash_password(new_password), int(selected)),
                    )
                after_user = row_to_dict(
                    fetch_one(
                        """
                        SELECT id, username, full_name, role, management_only, is_active
                        FROM users
                        WHERE id = ?
                        """,
                        (int(selected),),
                    )
                )
                audit_event(
                    "update",
                    "user",
                    int(selected),
                    before=before_user,
                    after=after_user,
                    notes="Usuario actualizado.",
                    actor_user_id=int(current_user()["id"]),
                )
                st.success("Usuario actualizado." if current_lang() == "es" else "User updated.")
                st.rerun()

    with st.expander("Caracteristicas del usuario" if current_lang() == "es" else "User characteristics"):
        if not df.empty:
            selected_characteristic_user = st.selectbox(
                t("user"),
                options=df["ID"].tolist(),
                format_func=lambda user_id: df[df["ID"] == user_id]["Usuario"].iloc[0],
                key="characteristic_user_id",
            )

            with st.form("user_characteristic_form", clear_on_submit=True):
                characteristic_type = st.selectbox(t("type"), USER_CHARACTERISTIC_TYPES)
                value = st.text_input(
                    "Valor" if current_lang() == "es" else "Value",
                    placeholder=(
                        "Ej. TAKIS, MONSTER, revision de ingredientes, BPM"
                        if current_lang() == "es"
                        else "Ex. TAKIS, MONSTER, ingredient review, GMP"
                    ),
                )
                notes = st.text_area(t("notes"))
                submitted = st.form_submit_button(
                    "Agregar caracteristica" if current_lang() == "es" else "Add characteristic",
                    use_container_width=True,
                )

            if submitted:
                if not value.strip():
                    st.error("Escribe el valor de la caracteristica." if current_lang() == "es" else "Enter the characteristic value.")
                else:
                    characteristic_id = execute_returning_id(
                        """
                        INSERT INTO user_characteristics
                            (user_id, characteristic_type, value, notes, created_by)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            int(selected_characteristic_user),
                            characteristic_type,
                            value.strip(),
                            notes.strip(),
                            int(current_user()["id"]),
                        ),
                    )
                    audit_event(
                        "create",
                        "user_characteristic",
                        characteristic_id,
                        before={},
                        after={
                            "user_id": int(selected_characteristic_user),
                            "characteristic_type": characteristic_type,
                            "value": value.strip(),
                            "notes": notes.strip(),
                        },
                        notes="Caracteristica de usuario agregada.",
                        actor_user_id=int(current_user()["id"]),
                    )
                    st.success("Caracteristica agregada." if current_lang() == "es" else "Characteristic added.")
                    st.rerun()

        characteristics = query_df(
            """
            SELECT
                c.id AS ID,
                u.full_name AS Usuario,
                c.characteristic_type AS Tipo,
                c.value AS Valor,
                c.notes AS Notas,
                creator.full_name AS Creado_por,
                c.created_at AS Fecha
            FROM user_characteristics c
            JOIN users u ON u.id = c.user_id
            LEFT JOIN users creator ON creator.id = c.created_by
            ORDER BY u.full_name, c.characteristic_type, c.value
            """
        )
        st.dataframe(localize_option_values(characteristics), use_container_width=True, hide_index=True)


def main() -> None:
    st.set_page_config(
        page_title="Control de actividades",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    init_db()

    st.markdown(
        """
        <style>
        :root {
            --crevel-red: #d71920;
            --crevel-yellow: #f2c230;
            --crevel-ink: #151515;
            --crevel-muted: #5f574a;
            --crevel-paper: #fffdf7;
            --crevel-bg: #f8f3e8;
            --crevel-line: #e3dac7;
        }
        .stApp {
            background: var(--crevel-bg);
            color: var(--crevel-ink);
        }
        .block-container {
            padding-top: 1.6rem;
            color: var(--crevel-ink);
        }
        h1, h2, h3, h4, h5, h6, p, label, span, div {
            color: var(--crevel-ink);
        }
        section[data-testid="stSidebar"] {
            background: var(--crevel-paper);
            border-right: 1px solid var(--crevel-line);
        }
        section[data-testid="stSidebar"] * {
            color: var(--crevel-ink);
        }
        section[data-testid="stSidebar"] [role="radiogroup"] label {
            border-radius: 8px;
            padding: 2px 6px;
        }
        section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
            background: #fff3bd;
        }
        div[data-testid="stMetric"] {
            background: var(--crevel-paper);
            border: 1px solid var(--crevel-line);
            border-radius: 8px;
            padding: 14px 16px;
            box-shadow: 0 8px 20px rgba(21, 21, 21, 0.06);
        }
        div[data-testid="stDataFrame"] {
            background: var(--crevel-paper);
            border: 1px solid var(--crevel-line);
            border-radius: 8px;
            padding: 4px;
        }
        div[data-testid="stAlert"] {
            border-radius: 8px;
            border-color: var(--crevel-line);
        }
        .stButton > button,
        .stFormSubmitButton > button,
        .stDownloadButton > button {
            border-radius: 8px;
            border: 1px solid #b9151b;
            background: var(--crevel-red);
            color: #ffffff;
            font-weight: 700;
        }
        .stButton > button:hover,
        .stFormSubmitButton > button:hover,
        .stDownloadButton > button:hover {
            border-color: #9f1117;
            background: #b9151b;
            color: #ffffff;
        }
        .stButton > button[kind="secondary"] {
            border-color: var(--crevel-line);
            background: var(--crevel-paper);
            color: var(--crevel-ink);
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
        }
        .stTabs [data-baseweb="tab"] {
            background: var(--crevel-paper);
            border: 1px solid var(--crevel-line);
            border-radius: 8px 8px 0 0;
        }
        .stTabs [aria-selected="true"] {
            background: #fff3bd;
            border-bottom-color: var(--crevel-yellow);
        }
        input, textarea, [data-baseweb="select"] {
            background: #ffffff;
            color: var(--crevel-ink);
        }
        hr {
            border-color: var(--crevel-line);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    if not current_user():
        render_login()
        return

    page = render_sidebar()
    if page == "dashboard":
        render_dashboard()
    elif page == "progress":
        render_progress()
    elif page == "self_assign":
        render_self_assign()
    elif page == "incidents":
        render_incidents()
    elif page == "reports":
        render_reports()
    elif page == "assignments":
        render_assignments()
    elif page == "catalog":
        render_catalog()
    elif page == "audit":
        render_audit()
    elif page == "users":
        render_users()


if __name__ == "__main__":
    main()
