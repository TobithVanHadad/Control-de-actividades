from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
DB_PATH = DATA_DIR / "actividades.db"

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
    "alta": "background-color: #fef3c7; color: #92400e; font-weight: 700;",
    "normal": "background-color: #dcfce7; color: #166534; font-weight: 700;",
    "baja": "background-color: #e2e8f0; color: #334155; font-weight: 700;",
}
USER_CHARACTERISTIC_TYPES = (
    "marca realizada",
    "especialidad",
    "certificacion",
    "habilidad",
    "experiencia",
    "otra",
)

px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = [
    "#d71920",
    "#f2c230",
    "#151515",
    "#16a34a",
    "#8a6f2a",
    "#6b7280",
]


def get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def configure_database(conn: sqlite3.Connection) -> None:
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


@st.cache_resource(show_spinner=False)
def init_db() -> None:
    with get_conn() as conn:
        configure_database(conn)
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
                unit_name TEXT NOT NULL,
                setup_minutes REAL NOT NULL DEFAULT 0,
                minutes_per_unit REAL NOT NULL DEFAULT 1,
                difficulty_factor REAL NOT NULL DEFAULT 1,
                active INTEGER NOT NULL DEFAULT 1,
                notes TEXT NOT NULL DEFAULT '',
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

        user_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "management_only" not in user_columns:
            conn.execute(
                "ALTER TABLE users ADD COLUMN management_only INTEGER NOT NULL DEFAULT 0"
            )

        assignment_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(assignments)").fetchall()
        }
        if "is_group" not in assignment_columns:
            conn.execute(
                "ALTER TABLE assignments ADD COLUMN is_group INTEGER NOT NULL DEFAULT 0"
            )

        admin_exists = conn.execute(
            "SELECT 1 FROM users WHERE username = 'admin'"
        ).fetchone()
        if not admin_exists:
            conn.execute(
                """
                INSERT INTO users (username, full_name, role, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                ("admin", "Administrador", "admin", hash_password("admin123")),
            )

        templates_count = conn.execute(
            "SELECT COUNT(*) AS total FROM activity_templates"
        ).fetchone()["total"]
        if templates_count == 0:
            conn.executemany(
                """
                INSERT INTO activity_templates
                    (name, unit_name, setup_minutes, minutes_per_unit, difficulty_factor, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "Revision de etiquetas",
                        "SKU",
                        20,
                        2.5,
                        1,
                        "Ejemplo inicial editable.",
                    ),
                    (
                        "Carga de evidencia",
                        "archivo",
                        10,
                        4,
                        1,
                        "Ejemplo inicial editable.",
                    ),
                ],
            )

        conn.execute(
            """
            INSERT OR IGNORE INTO activity_templates
                (name, unit_name, setup_minutes, minutes_per_unit, difficulty_factor, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Revision informacion ingenieria etiqueta",
                "SKU",
                0,
                84,
                1,
                "Estandar piloto basado en MASTER ETIQUETAS: 5 SKU por persona por dia, asumiendo 7 horas efectivas. Recalcular tras 2 semanas con minutos reales.",
            ),
        )


def query_df(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_conn() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def fetch_all(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def fetch_one(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params: tuple = ()) -> None:
    with get_conn() as conn:
        conn.execute(sql, params)


def execute_returning_id(sql: str, params: tuple = ()) -> int:
    with get_conn() as conn:
        cursor = conn.execute(sql, params)
        return int(cursor.lastrowid)


def row_to_dict(row: sqlite3.Row | None) -> dict:
    return dict(row) if row else {}


def json_dump(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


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
        conn.execute(
            "DELETE FROM assignment_members WHERE assignment_id = ?",
            (assignment_id,),
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO assignment_members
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


def priority_styler(df: pd.DataFrame):
    if df.empty or "Prioridad" not in df.columns:
        return df

    def style_row(row: pd.Series) -> list[str]:
        priority = str(row.get("Prioridad", "")).lower()
        style = PRIORITY_CELL_STYLES.get(priority, "")
        return [style if column == "Prioridad" else "" for column in row.index]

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
                    f"Nueva asignacion: {row.title} para {row.responsable}.",
                )
            )

        if due:
            days_left = (due - today).days
            if days_left < 0:
                alerts.append(
                    (
                        "error",
                        f"Vencida: {row.title} debio terminar el {due.isoformat()} y va en {progress:.1f}%.",
                    )
                )
            elif days_left <= 2 and progress < 100:
                alerts.append(
                    (
                        "warning",
                        f"Por vencer: {row.title} termina el {due.isoformat()} y va en {progress:.1f}%.",
                    )
                )

        if float(row.expected_hours) > 0 and float(row.worked_hours) >= float(row.expected_hours) * 0.9 and progress < 100:
            alerts.append(
                (
                    "warning",
                    f"Tiempo casi agotado: {row.title} lleva {row.worked_hours:.1f}h de {row.expected_hours:.1f}h estimadas.",
                )
            )

    if not alerts:
        return

    st.subheader("Avisos")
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
    st.caption(f"Mes proyectado: {start.isoformat()} a {end.isoformat()}")

    if projection.empty:
        st.info("Todavia no hay avances este mes para proyectar.")
        return

    st.dataframe(
        projection,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Horas actuales": st.column_config.NumberColumn(format="%.2f"),
            "Promedio diario": st.column_config.NumberColumn(format="%.2f"),
            "Proyeccion mensual": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    fig = px.bar(
        projection,
        x="Responsable",
        y=["Unidades actuales", "Proyeccion mensual"],
        barmode="group",
        labels={"value": "Unidades", "variable": "Indicador"},
    )
    fig.update_layout(margin=dict(l=0, r=0, t=10, b=0), yaxis_title="Unidades")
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
            name="Tiempo estimado",
            marker_color="#d8d2c4",
            opacity=0.75,
            hovertemplate="%{y}<br>Estimado: %{x:.2f} h<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=chart_df["label"],
            x=chart_df["worked_hours"],
            orientation="h",
            name="Tiempo real reportado",
            marker_color="#d71920",
            hovertemplate="%{y}<br>Real reportado: %{x:.2f} h<extra></extra>",
        )
    )
    fig.update_layout(
        barmode="overlay",
        height=max(360, 34 * len(chart_df)),
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis_title="Horas",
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
            t.unit_name,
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
        label = f"Semana {start.isoformat()} a {end.isoformat()}"
        return start, end, label

    start = anchor.replace(day=1)
    if start.month == 12:
        next_month = start.replace(year=start.year + 1, month=1, day=1)
    else:
        next_month = start.replace(month=start.month + 1, day=1)
    end = next_month - timedelta(days=1)
    label = f"Mes {start.strftime('%Y-%m')}"
    return start, end, label


def period_progress_df(start: date, end: date, user_filter: int | None = None) -> pd.DataFrame:
    where_user = ""
    params: list[object] = [start.isoformat(), end.isoformat()]
    if user_filter is not None:
        where_user = "AND p.user_id = ?"
        params.append(user_filter)

    return query_df(
        f"""
        SELECT
            p.entry_date AS Fecha,
            u.full_name AS Responsable,
            u.username AS Usuario,
            a.title AS Asignacion,
            a.priority AS Prioridad,
            CASE WHEN a.is_group = 1 THEN 'grupal' ELSE 'individual' END AS Tipo_asignacion,
            t.name AS Actividad,
            t.unit_name AS Unidad,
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
        st.info("No hay asignaciones para mostrar en la semana.")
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
        st.info("No hay asignaciones activas dentro de esta semana.")
        return

    timeline_df = pd.DataFrame(rows)
    fig = px.timeline(
        timeline_df,
        x_start="Inicio",
        x_end="Fin",
        y="Asignacion",
        color="Prioridad",
        color_discrete_map=PRIORITY_COLOR_MAP,
        hover_data=["Estatus", "Avance", "Responsable", "Tipo"],
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        height=max(360, 38 * len(timeline_df)),
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis_title="Semana",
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
            labels={"Fecha": "Dia", "Unidades": "Unidades"},
        )
        day_fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(day_fig, use_container_width=True)


def render_login() -> None:
    st.title("Control de actividades")
    st.caption("Control interno de avances, tiempos y actividades.")

    with st.form("login_form"):
        username = st.text_input("Usuario")
        password = st.text_input("Contrasena", type="password")
        submitted = st.form_submit_button("Entrar", use_container_width=True)

    if submitted:
        user = authenticate(username, password)
        if user:
            st.session_state.user = dict(user)
            st.rerun()
        else:
            st.error("Usuario o contrasena incorrectos.")


def render_sidebar() -> str:
    user = current_user()
    assert user is not None

    st.sidebar.title("Actividades")
    st.sidebar.caption(f"{user['full_name']} - {user['role']}")

    menu = ["Dashboard", "Mis avances", "Autoasignar", "Incidentes", "Reportes"]
    if user["role"] in ("admin", "jefe"):
        menu.extend(["Asignaciones", "Catalogo", "Auditoria"])
    if user["role"] == "admin":
        menu.append("Usuarios")

    selected = st.sidebar.radio("Menu", menu, label_visibility="collapsed")
    if st.sidebar.button("Salir", use_container_width=True):
        st.session_state.clear()
        st.rerun()
    return selected


def render_dashboard() -> None:
    user = current_user()
    assert user is not None

    st.title("Dashboard")
    user_filter = user["id"] if user["role"] == "usuario" else None
    df = assignment_metrics_df(user_filter)

    if df.empty:
        st.warning("Todavia no hay asignaciones.")
        return

    active = df[~df["status"].isin(["terminada", "cancelada"])]
    done = df[df["status"] == "terminada"]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Asignaciones abiertas", len(active))
    col2.metric("Terminadas", len(done))
    col3.metric("Avance promedio", f"{df['progress_pct'].mean():.1f}%")
    col4.metric("Atrasadas", int(df["is_late"].sum()))

    render_notifications(df, user["role"])

    st.subheader("Linea de tiempo semanal")
    week_anchor = st.date_input("Semana del dashboard", value=date.today(), key="dashboard_week")
    week_start_date, week_end_date, week_label = period_bounds("Semana", week_anchor)
    st.caption(week_label)
    render_weekly_timeline(week_start_date, week_end_date, user_filter)

    st.subheader("Proyeccion mensual")
    projection_anchor = st.date_input("Mes de proyeccion", value=date.today(), key="dashboard_month")
    render_monthly_projection(projection_anchor, user_filter)

    st.subheader("Avance por asignacion")
    chart_df = df[["title", "responsable", "progress_pct", "status"]].copy()
    chart_df["asignacion"] = chart_df["title"] + " - " + chart_df["responsable"]
    fig = px.bar(
        chart_df,
        x="progress_pct",
        y="asignacion",
        color="status",
        orientation="h",
        range_x=[0, 100],
        labels={"progress_pct": "Avance %", "asignacion": ""},
    )
    fig.update_layout(height=max(360, 34 * len(chart_df)), margin=dict(l=0, r=0, t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Tiempo estimado vs real reportado")
    render_estimated_vs_actual(df)

    st.subheader("Detalle")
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
            "title": "Asignacion",
            "responsable": "Responsable",
            "actividad": "Actividad",
            "unit_name": "Unidad",
            "total_units": "Total",
            "units_done": "Hecho",
            "remaining_units": "Pendiente",
            "progress_pct": "Avance %",
            "expected_hours": "Horas est.",
            "worked_hours": "Horas reales",
            "estimated_remaining_hours": "Horas pendientes est.",
            "productivity_pct": "Productividad %",
            "priority": "Prioridad",
            "status": "Estatus",
            "due_date": "Fecha compromiso",
            "ultimo_bloqueo": "Bloqueo",
        }
    )
    st.dataframe(
        priority_styler(display),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Avance %": st.column_config.ProgressColumn(
                "Avance %",
                min_value=0,
                max_value=100,
                format="%.1f%%",
            ),
            "Horas est.": st.column_config.NumberColumn(format="%.2f"),
            "Horas reales": st.column_config.NumberColumn(format="%.2f"),
            "Horas pendientes est.": st.column_config.NumberColumn(format="%.2f"),
            "Productividad %": st.column_config.NumberColumn(format="%.1f%%"),
        },
    )

    export_df = display.copy()
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="dashboard")
    st.download_button(
        "Descargar Excel",
        buffer.getvalue(),
        file_name=f"dashboard_actividades_{date.today().isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_progress() -> None:
    user = current_user()
    assert user is not None

    st.title("Mis avances")
    assignments = assignment_metrics_df(user["id"])

    if assignments.empty:
        st.warning("No tienes asignaciones.")
        return

    render_notifications(assignments, user["role"])

    open_assignments = assignments[
        ~assignments["status"].isin(["terminada", "cancelada"])
    ]
    if open_assignments.empty:
        st.success("No tienes asignaciones abiertas.")
    else:
        labels = {
            int(row.id): f"{row.title} - {row.units_done:g}/{row.total_units:g} {row.unit_name} ({row.progress_pct:.1f}%)"
            for row in open_assignments.itertuples()
        }
        selected_id = st.selectbox(
            "Asignacion",
            options=list(labels.keys()),
            format_func=lambda assignment_id: labels[assignment_id],
        )
        selected = open_assignments[open_assignments["id"] == selected_id].iloc[0]

        col1, col2, col3 = st.columns(3)
        col1.metric("Avance", f"{selected['progress_pct']:.1f}%")
        col2.metric("Pendiente", f"{selected['remaining_units']:g} {selected['unit_name']}")
        col3.metric("Tiempo pendiente est.", f"{selected['estimated_remaining_hours']:.1f} h")

        with st.form("progress_form", clear_on_submit=True):
            entry_date = st.date_input("Fecha", value=date.today())
            units_done = st.number_input(
                f"{selected['unit_name']} terminados",
                min_value=0.0,
                max_value=float(selected["remaining_units"]),
                step=1.0,
            )
            minutes_worked = st.number_input(
                "Minutos trabajados",
                min_value=0.0,
                step=15.0,
                value=0.0,
            )
            blocker = st.text_input("Bloqueo o motivo de atraso")
            comment = st.text_area("Comentario")
            submitted = st.form_submit_button("Guardar avance", use_container_width=True)

        if submitted:
            if units_done <= 0 and minutes_worked <= 0 and not blocker.strip():
                st.error("Registra unidades, minutos o un bloqueo.")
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
                st.success("Avance guardado.")
                st.rerun()

    st.subheader("Historial")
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

    st.title("Asignaciones")
    if not require_roles("admin", "jefe"):
        st.error("No tienes permiso para esta seccion.")
        return

    users = fetch_all(
        "SELECT id, full_name, username FROM users WHERE is_active = 1 ORDER BY full_name"
    )
    templates = fetch_all(
        """
        SELECT id, name, unit_name, setup_minutes, minutes_per_unit, difficulty_factor
        FROM activity_templates
        WHERE active = 1
        ORDER BY name
        """
    )

    if not users or not templates:
        st.warning("Necesitas usuarios y actividades activas para asignar trabajo.")
        return

    user_options = {
        int(row["id"]): f"{row['full_name']} ({row['username']})" for row in users
    }
    template_options = {
        int(row["id"]): f"{row['name']} - unidad: {row['unit_name']}" for row in templates
    }

    with st.form("assignment_form"):
        title = st.text_input("Titulo de asignacion")
        template_id = st.selectbox(
            "Actividad", options=list(template_options), format_func=template_options.get
        )
        assigned_to = st.selectbox(
            "Responsable", options=list(user_options), format_func=user_options.get
        )
        is_group = st.checkbox("Asignacion grupal")
        group_members = []
        if is_group:
            group_members = st.multiselect(
                "Miembros del grupo",
                options=list(user_options),
                default=[assigned_to],
                format_func=user_options.get,
            )
        total_units = st.number_input("Cantidad total", min_value=1.0, step=1.0)
        daily_hours = st.number_input(
            "Horas efectivas por dia para estimar", min_value=1.0, max_value=12.0, value=7.0, step=0.5
        )
        priority = st.selectbox("Prioridad", PRIORITIES)
        has_due_date = st.checkbox("Usar fecha compromiso")
        due_date_value = st.date_input("Fecha compromiso", value=date.today())
        due_date = due_date_value if has_due_date else None
        notes = st.text_area("Notas")
        submitted = st.form_submit_button("Crear asignacion", use_container_width=True)

    if submitted:
        if not title.strip():
            st.error("Escribe un titulo.")
        else:
            final_member_ids = sorted(
                {int(assigned_to)} | {int(member) for member in group_members}
            )
            if is_group and not final_member_ids:
                st.error("Selecciona al menos un miembro del grupo.")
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
            st.success("Asignacion creada.")
            st.rerun()

    st.subheader("Asignaciones actuales")
    df = assignment_metrics_df()
    if df.empty:
        st.info("Todavia no hay asignaciones creadas.")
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
    display_df = display_df.rename(
        columns={
            "id": "ID",
            "title": "Asignacion",
            "responsable": "Responsable",
            "actividad": "Actividad",
            "members": "Miembros",
            "total_units": "Total",
            "units_done": "Hecho",
            "progress_pct": "Avance %",
            "expected_hours": "Horas est.",
            "status": "Estatus",
            "priority": "Prioridad",
            "due_date": "Fecha compromiso",
        }
    )
    display_df = display_df[
        [
            "ID",
            "Asignacion",
            "Tipo",
            "Responsable",
            "Miembros",
            "Actividad",
            "Total",
            "Hecho",
            "Avance %",
            "Horas est.",
            "Estatus",
            "Prioridad",
            "Fecha compromiso",
        ]
    ]
    open_display = display_df[~display_df["Estatus"].isin(["terminada", "cancelada"])]
    historical_display = display_df[display_df["Estatus"].isin(["terminada", "cancelada"])]

    tab_open, tab_history = st.tabs(["Abiertas", "Historico"])
    with tab_open:
        st.dataframe(priority_styler(open_display), use_container_width=True, hide_index=True)
    with tab_history:
        st.dataframe(priority_styler(historical_display), use_container_width=True, hide_index=True)

    with st.expander("Editar asignacion"):
        selected_edit = st.selectbox(
            "Asignacion a editar",
            options=df["id"].tolist(),
            format_func=lambda assignment_id: df[df["id"] == assignment_id]["title"].iloc[0],
            key="edit_assignment_id",
        )
        current = assignment_snapshot(int(selected_edit))
        current_units_done = float(df[df["id"] == selected_edit]["units_done"].iloc[0])
        current_member_ids = assignment_member_ids(int(selected_edit))
        if not current_member_ids:
            current_member_ids = [int(current["assigned_to"])]

        with st.form("edit_assignment_form"):
            edit_title = st.text_input("Titulo", value=str(current["title"]))
            edit_template = st.selectbox(
                "Actividad",
                options=list(template_options),
                format_func=template_options.get,
                index=list(template_options).index(int(current["template_id"]))
                if int(current["template_id"]) in template_options
                else 0,
            )
            edit_assigned_to = st.selectbox(
                "Responsable",
                options=list(user_options),
                format_func=user_options.get,
                index=list(user_options).index(int(current["assigned_to"]))
                if int(current["assigned_to"]) in user_options
                else 0,
            )
            edit_is_group = st.checkbox(
                "Asignacion grupal",
                value=bool(current.get("is_group")),
                key="edit_is_group",
            )
            edit_group_members = []
            if edit_is_group:
                edit_group_members = st.multiselect(
                    "Miembros del grupo",
                    options=list(user_options),
                    default=[
                        member_id
                        for member_id in current_member_ids
                        if member_id in user_options
                    ],
                    format_func=user_options.get,
                    key="edit_group_members",
                )
            edit_total_units = st.number_input(
                "Cantidad total",
                min_value=1.0,
                step=1.0,
                value=float(current["total_units"]),
            )
            edit_daily_hours = st.number_input(
                "Horas efectivas por dia para estimar",
                min_value=1.0,
                max_value=12.0,
                value=float(current["daily_capacity_minutes"]) / 60,
                step=0.5,
            )
            edit_priority = st.selectbox(
                "Prioridad",
                PRIORITIES,
                index=PRIORITIES.index(current["priority"])
                if current["priority"] in PRIORITIES
                else 0,
            )
            edit_status = st.selectbox(
                "Estatus",
                STATUSES,
                index=STATUSES.index(current["status"])
                if current["status"] in STATUSES
                else 0,
            )
            edit_has_due = st.checkbox(
                "Usar fecha compromiso",
                value=bool(current.get("due_date")),
                key="edit_due_checkbox",
            )
            edit_due_value = st.date_input(
                "Fecha compromiso",
                value=date.fromisoformat(current["due_date"])
                if current.get("due_date")
                else date.today(),
            )
            edit_notes = st.text_area("Notas", value=str(current["notes"] or ""))
            edit_reason = st.text_input("Motivo del cambio")
            edit_submitted = st.form_submit_button("Guardar cambios", use_container_width=True)

        if edit_submitted:
            if not edit_title.strip():
                st.error("El titulo no puede quedar vacio.")
            elif edit_total_units < current_units_done:
                st.error(
                    f"No puedes dejar total menor a lo ya capturado ({current_units_done:g})."
                )
            else:
                edit_final_member_ids = sorted(
                    {int(edit_assigned_to)}
                    | {int(member) for member in edit_group_members}
                )
                if edit_is_group and not edit_final_member_ids:
                    st.error("Selecciona al menos un miembro del grupo.")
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
                st.success("Asignacion actualizada.")
                st.rerun()

    with st.expander("Cancelar o borrar asignacion mal creada"):
        selected_cancel = st.selectbox(
            "Asignacion",
            options=df["id"].tolist(),
            format_func=lambda assignment_id: df[df["id"] == assignment_id]["title"].iloc[0],
            key="cancel_assignment_id",
        )
        cancel_reason = st.text_input("Motivo", key="cancel_reason")
        confirm_cancel = st.checkbox(
            "Confirmo que quiero cancelarla y sacarla de las abiertas",
            key="confirm_cancel_assignment",
        )
        if st.button("Cancelar asignacion", type="primary"):
            if not confirm_cancel:
                st.error("Marca la confirmacion para cancelar la asignacion.")
            else:
                set_assignment_status(
                    int(selected_cancel),
                    "cancelada",
                    int(user["id"]),
                    cancel_reason.strip() or "Cancelada/borrada por asignacion incorrecta.",
                )
                st.success("Asignacion cancelada. Queda en historico.")
                st.rerun()

    with st.expander("Cambiar estatus de una asignacion"):
        if not df.empty:
            selected = st.selectbox(
                "Asignacion",
                options=df["id"].tolist(),
                format_func=lambda assignment_id: df[df["id"] == assignment_id]["title"].iloc[0],
                key="status_assignment",
            )
            status = st.selectbox("Nuevo estatus", STATUSES)
            status_reason = st.text_input("Motivo del cambio de estatus")
            if st.button("Actualizar estatus"):
                set_assignment_status(
                    int(selected),
                    status,
                    int(user["id"]),
                    status_reason.strip(),
                )
                st.success("Estatus actualizado.")
                st.rerun()

    with st.expander("Historial de estatus"):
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

    st.title("Autoasignar")
    st.caption("Elige una actividad activa del catalogo y crea una asignacion para ti.")

    templates = fetch_all(
        """
        SELECT id, name, unit_name, setup_minutes, minutes_per_unit, difficulty_factor, notes
        FROM activity_templates
        WHERE active = 1
        ORDER BY name
        """
    )
    if not templates:
        st.warning("No hay actividades activas en el catalogo.")
        return

    template_options = {
        int(row["id"]): f"{row['name']} - unidad: {row['unit_name']}" for row in templates
    }

    with st.form("self_assign_form"):
        template_id = st.selectbox(
            "Actividad del catalogo",
            options=list(template_options),
            format_func=template_options.get,
        )
        selected_template = next(row for row in templates if int(row["id"]) == int(template_id))
        default_title = f"{selected_template['name']} - {user['full_name']}"
        title = st.text_input("Titulo", value=default_title)
        total_units = st.number_input(
            f"Cantidad total ({selected_template['unit_name']})",
            min_value=1.0,
            step=1.0,
        )
        daily_hours = st.number_input(
            "Horas efectivas por dia para estimar",
            min_value=1.0,
            max_value=12.0,
            value=7.0,
            step=0.5,
        )
        priority = st.selectbox("Prioridad", PRIORITIES, index=PRIORITIES.index("normal"))
        has_due_date = st.checkbox("Usar fecha compromiso")
        due_date_value = st.date_input("Fecha compromiso", value=date.today())
        notes = st.text_area("Notas")
        submitted = st.form_submit_button("Autoasignarme", use_container_width=True)

    expected_minutes = (
        float(selected_template["setup_minutes"])
        + float(total_units)
        * float(selected_template["minutes_per_unit"])
        * float(selected_template["difficulty_factor"])
    )
    st.info(
        f"Estimado: {expected_minutes / 60:.2f} horas "
        f"({expected_minutes / (daily_hours * 60):.2f} dias efectivos)."
    )

    if submitted:
        if not title.strip():
            st.error("Escribe un titulo.")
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
            st.success("Actividad autoasignada.")
            st.rerun()

    st.subheader("Mis asignaciones abiertas")
    my_assignments = assignment_metrics_df(int(user["id"]))
    if my_assignments.empty:
        st.info("No tienes asignaciones.")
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
            "title": "Asignacion",
            "actividad": "Actividad",
            "total_units": "Total",
            "units_done": "Hecho",
            "progress_pct": "Avance %",
            "expected_hours": "Horas est.",
            "worked_hours": "Horas reales",
            "priority": "Prioridad",
            "status": "Estatus",
            "due_date": "Fecha compromiso",
        }
    )
    st.dataframe(priority_styler(display), use_container_width=True, hide_index=True)


def render_catalog() -> None:
    st.title("Catalogo de actividades")
    if not require_roles("admin", "jefe"):
        st.error("No tienes permiso para esta seccion.")
        return

    with st.form("template_form"):
        name = st.text_input("Actividad")
        unit_name = st.text_input("Unidad de medicion", value="SKU")
        setup_minutes = st.number_input("Minutos fijos/preparacion", min_value=0.0, step=5.0)
        minutes_per_unit = st.number_input("Minutos por unidad", min_value=0.1, step=0.5, value=1.0)
        difficulty_factor = st.number_input(
            "Factor de dificultad", min_value=0.1, max_value=5.0, step=0.1, value=1.0
        )
        notes = st.text_area("Notas del estandar")
        submitted = st.form_submit_button("Guardar actividad", use_container_width=True)

    if submitted:
        if not name.strip() or not unit_name.strip():
            st.error("Actividad y unidad son obligatorias.")
        else:
            try:
                execute(
                    """
                    INSERT INTO activity_templates
                        (name, unit_name, setup_minutes, minutes_per_unit, difficulty_factor, notes)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name.strip(),
                        unit_name.strip(),
                        float(setup_minutes),
                        float(minutes_per_unit),
                        float(difficulty_factor),
                        notes.strip(),
                    ),
                )
                st.success("Actividad guardada.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Ya existe una actividad con ese nombre.")

    df = query_df(
        """
        SELECT
            id AS ID,
            name AS Actividad,
            unit_name AS Unidad,
            setup_minutes AS 'Minutos fijos',
            minutes_per_unit AS 'Minutos por unidad',
            difficulty_factor AS Factor,
            active AS Activa,
            notes AS Notas
        FROM activity_templates
        ORDER BY active DESC, name
        """
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    with st.expander("Editar actividad existente"):
        if not df.empty:
            selected = st.selectbox(
                "Actividad",
                options=df["ID"].tolist(),
                format_func=lambda template_id: df[df["ID"] == template_id]["Actividad"].iloc[0],
                key="edit_template_id",
            )
            row = df[df["ID"] == selected].iloc[0]

            with st.form("edit_template_form"):
                edit_name = st.text_input("Nombre", value=str(row["Actividad"]))
                edit_unit = st.text_input("Unidad", value=str(row["Unidad"]))
                edit_setup = st.number_input(
                    "Minutos fijos/preparacion",
                    min_value=0.0,
                    step=5.0,
                    value=float(row["Minutos fijos"]),
                )
                edit_minutes = st.number_input(
                    "Minutos por unidad",
                    min_value=0.1,
                    step=0.5,
                    value=float(row["Minutos por unidad"]),
                )
                edit_factor = st.number_input(
                    "Factor de dificultad",
                    min_value=0.1,
                    max_value=5.0,
                    step=0.1,
                    value=float(row["Factor"]),
                )
                edit_active = st.checkbox("Activa", value=bool(row["Activa"]))
                edit_notes = st.text_area("Notas", value=str(row["Notas"] or ""))
                edit_submitted = st.form_submit_button("Guardar cambios", use_container_width=True)

            if edit_submitted:
                if not edit_name.strip() or not edit_unit.strip():
                    st.error("Nombre y unidad son obligatorios.")
                else:
                    try:
                        execute(
                            """
                            UPDATE activity_templates
                            SET name = ?,
                                unit_name = ?,
                                setup_minutes = ?,
                                minutes_per_unit = ?,
                                difficulty_factor = ?,
                                active = ?,
                                notes = ?
                            WHERE id = ?
                            """,
                            (
                                edit_name.strip(),
                                edit_unit.strip(),
                                float(edit_setup),
                                float(edit_minutes),
                                float(edit_factor),
                                1 if edit_active else 0,
                                edit_notes.strip(),
                                int(selected),
                            ),
                        )
                        st.success("Actividad actualizada.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Ya existe otra actividad con ese nombre.")


def render_incidents() -> None:
    user = current_user()
    assert user is not None

    st.title("Incidentes")
    st.caption("Registra tiempo no productivo como meetings, capacitacion, bloqueos u otros eventos.")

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
            "Registrar para",
            options=list(user_options),
            format_func=user_options.get,
        )

    with st.form("incident_form", clear_on_submit=True):
        incident_date = st.date_input("Fecha", value=date.today())
        incident_type = st.selectbox("Tipo", INCIDENT_TYPES)
        title = st.text_input("Titulo", placeholder="Ej. Junta semanal, capacitacion BPM, reunion con compras")
        minutes = st.number_input("Minutos", min_value=0.0, step=15.0, value=30.0)
        notes = st.text_area("Notas")
        submitted = st.form_submit_button("Guardar incidente", use_container_width=True)

    if submitted:
        if minutes <= 0:
            st.error("Registra minutos mayores a cero.")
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
            st.success("Incidente guardado.")
            st.rerun()

    st.subheader("Ultimos incidentes")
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
    st.dataframe(df, use_container_width=True, hide_index=True)


def render_reports() -> None:
    user = current_user()
    assert user is not None

    st.title("Reportes")
    st.caption("Cortes semanales y mensuales con avances, horas productivas e incidentes.")

    col1, col2 = st.columns([1, 2])
    period_type = col1.selectbox("Periodo", ["Semana", "Mes"])
    anchor = col2.date_input("Fecha dentro del periodo", value=date.today())
    start, end, label = period_bounds(period_type, anchor)

    user_filter = int(user["id"]) if user["role"] == "usuario" else None
    selected_label = "Todos"
    if user["role"] in ("admin", "jefe"):
        users = fetch_all(
            "SELECT id, full_name, username FROM users WHERE is_active = 1 ORDER BY full_name"
        )
        options = {0: "Todos"}
        options.update(
            {int(row["id"]): f"{row['full_name']} ({row['username']})" for row in users}
        )
        selected_user = st.selectbox(
            "Responsable",
            options=list(options),
            format_func=options.get,
        )
        selected_label = options[selected_user]
        user_filter = None if selected_user == 0 else int(selected_user)

    st.info(f"{label} | Responsable: {selected_label}")

    if period_type == "Semana":
        st.subheader("Linea de tiempo semanal")
        render_weekly_timeline(start, end, user_filter)
    else:
        st.subheader("Proyeccion mensual")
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
    metric1.metric("Unidades", f"{total_units:g}")
    metric2.metric("Horas productivas", f"{productive_hours:.2f}")
    metric3.metric("Horas incidentes", f"{incident_hours:.2f}")
    metric4.metric("Meetings", f"{meeting_hours:.2f} h")
    metric5.metric("Capacitacion", f"{training_hours:.2f} h")

    if not summary_df.empty:
        st.subheader("Resumen por responsable")
        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Horas productivas": st.column_config.NumberColumn(format="%.2f"),
                "Horas incidentes": st.column_config.NumberColumn(format="%.2f"),
                "Horas meetings": st.column_config.NumberColumn(format="%.2f"),
                "Horas capacitacion": st.column_config.NumberColumn(format="%.2f"),
                "Horas reportadas": st.column_config.NumberColumn(format="%.2f"),
            },
        )

        chart_df = summary_df.melt(
            id_vars=["Responsable"],
            value_vars=["Horas productivas", "Horas incidentes"],
            var_name="Tipo",
            value_name="Horas",
        )
        fig = px.bar(
            chart_df,
            x="Responsable",
            y="Horas",
            color="Tipo",
            barmode="group",
            labels={"Horas": "Horas", "Responsable": ""},
        )
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No hay avances ni incidentes en este periodo.")

    if not incidents_df.empty:
        st.subheader("Incidentes por tipo")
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

    tab1, tab2 = st.tabs(["Avances", "Incidentes"])
    with tab1:
        st.dataframe(priority_styler(progress_df), use_container_width=True, hide_index=True)
    with tab2:
        st.dataframe(incidents_df, use_container_width=True, hide_index=True)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_df.to_excel(writer, index=False, sheet_name="resumen")
        progress_df.to_excel(writer, index=False, sheet_name="avances")
        incidents_df.to_excel(writer, index=False, sheet_name="incidentes")

    safe_label = label.lower().replace(" ", "_").replace(":", "").replace("/", "-")
    st.download_button(
        "Descargar reporte Excel",
        buffer.getvalue(),
        file_name=f"reporte_{safe_label}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_audit() -> None:
    user = current_user()
    assert user is not None

    st.title("Auditoria")
    if not require_roles("admin", "jefe"):
        st.error("No tienes permiso para esta seccion.")
        return

    start, end, label = period_bounds("Semana", date.today())
    col1, col2 = st.columns(2)
    start_date = col1.date_input("Desde", value=start)
    end_date = col2.date_input("Hasta", value=end)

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
    st.subheader("Bitacora de cambios")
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
    st.subheader("Historial de estatus")
    st.dataframe(status_df, use_container_width=True, hide_index=True)

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        audit_df.to_excel(writer, index=False, sheet_name="auditoria")
        status_df.to_excel(writer, index=False, sheet_name="estatus")

    st.download_button(
        "Descargar auditoria Excel",
        buffer.getvalue(),
        file_name=f"auditoria_{start_date.isoformat()}_{end_date.isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_users() -> None:
    st.title("Usuarios")
    if not require_roles("admin"):
        st.error("Solo admin puede administrar usuarios.")
        return

    with st.form("user_form"):
        username = st.text_input("Usuario")
        full_name = st.text_input("Nombre completo")
        role = st.selectbox("Rol", ROLES)
        management_only = st.checkbox(
            "Solo visible para jefes/admin",
            help="Usalo para directivos o jefes cuyas actividades no deben aparecer ante usuarios operativos.",
        )
        password = st.text_input("Contrasena temporal", type="password")
        submitted = st.form_submit_button("Crear usuario", use_container_width=True)

    if submitted:
        if not username.strip() or not full_name.strip() or not password:
            st.error("Completa usuario, nombre y contrasena.")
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
                st.success("Usuario creado.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Ese usuario ya existe.")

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
    st.dataframe(df, use_container_width=True, hide_index=True)

    with st.expander("Cambiar contrasena o activar usuario"):
        if not df.empty:
            selected = st.selectbox(
                "Usuario",
                options=df["ID"].tolist(),
                format_func=lambda user_id: df[df["ID"] == user_id]["Usuario"].iloc[0],
            )
            new_password = st.text_input("Nueva contrasena", type="password")
            active = st.toggle("Activo", value=bool(df[df["ID"] == selected]["Activo"].iloc[0]))
            selected_management_only = st.checkbox(
                "Solo visible para jefes/admin",
                value=bool(df[df["ID"] == selected]["Solo jefes"].iloc[0]),
            )
            if st.button("Guardar cambios de usuario"):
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
                st.success("Usuario actualizado.")
                st.rerun()

    with st.expander("Caracteristicas del usuario"):
        if not df.empty:
            selected_characteristic_user = st.selectbox(
                "Usuario",
                options=df["ID"].tolist(),
                format_func=lambda user_id: df[df["ID"] == user_id]["Usuario"].iloc[0],
                key="characteristic_user_id",
            )

            with st.form("user_characteristic_form", clear_on_submit=True):
                characteristic_type = st.selectbox("Tipo", USER_CHARACTERISTIC_TYPES)
                value = st.text_input(
                    "Valor",
                    placeholder="Ej. TAKIS, MONSTER, revision de ingredientes, BPM",
                )
                notes = st.text_area("Notas")
                submitted = st.form_submit_button("Agregar caracteristica", use_container_width=True)

            if submitted:
                if not value.strip():
                    st.error("Escribe el valor de la caracteristica.")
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
                    st.success("Caracteristica agregada.")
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
        st.dataframe(characteristics, use_container_width=True, hide_index=True)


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
    if page == "Dashboard":
        render_dashboard()
    elif page == "Mis avances":
        render_progress()
    elif page == "Autoasignar":
        render_self_assign()
    elif page == "Incidentes":
        render_incidents()
    elif page == "Reportes":
        render_reports()
    elif page == "Asignaciones":
        render_assignments()
    elif page == "Catalogo":
        render_catalog()
    elif page == "Auditoria":
        render_audit()
    elif page == "Usuarios":
        render_users()


if __name__ == "__main__":
    main()
