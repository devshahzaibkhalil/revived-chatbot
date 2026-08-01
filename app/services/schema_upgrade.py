"""Small idempotent compatibility upgrades for existing Revived databases."""
from sqlalchemy import inspect, text


def _add_column_if_missing(connection, table, existing, name, sql_type):
    if name not in existing:
        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
        existing.add(name)


def ensure_v6_schema(engine):
    """Add V6 columns when an older SQLite/PostgreSQL database is reused."""
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "revived_leads" not in table_names or "revived_email_logs" not in table_names:
        return

    dialect = engine.dialect.name
    timestamp_type = "TIMESTAMP" if dialect == "postgresql" else "DATETIME"
    lead_columns = {column["name"] for column in inspector.get_columns("revived_leads")}
    email_columns = {column["name"] for column in inspector.get_columns("revived_email_logs")}

    with engine.begin() as connection:
        _add_column_if_missing(connection, "revived_leads", lead_columns, "duplicate_status", "VARCHAR(20) DEFAULT 'Unique' NOT NULL")
        _add_column_if_missing(connection, "revived_leads", lead_columns, "duplicate_of_lead_id", "VARCHAR(36)")
        _add_column_if_missing(connection, "revived_leads", lead_columns, "duplicate_reason", "VARCHAR(500)")
        _add_column_if_missing(connection, "revived_leads", lead_columns, "duplicate_checked_at", timestamp_type)
        _add_column_if_missing(connection, "revived_email_logs", email_columns, "notification_type", "VARCHAR(40) DEFAULT 'general' NOT NULL")

        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_revived_leads_duplicate_status ON revived_leads (duplicate_status)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_revived_leads_duplicate_of_lead_id ON revived_leads (duplicate_of_lead_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_revived_email_logs_notification_type ON revived_email_logs (notification_type)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_revived_email_logs_delivery_status ON revived_email_logs (delivery_status)"))
