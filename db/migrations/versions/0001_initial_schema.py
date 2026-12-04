"""Create the PostgreSQL schema and source catalogue."""

from pathlib import Path

from alembic import context, op


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def _execute_script(direction: str) -> None:
    sql = Path(__file__).with_name(f"{revision}_{direction}.sql").read_text(encoding="utf-8")
    if context.is_offline_mode():
        # Alembic adds the terminating semicolon in the SQL output.
        op.execute(sql.rstrip().removesuffix(";"))
    else:
        # These are static migration scripts. No request values enter the SQL.
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _execute_script("upgrade")


def downgrade() -> None:
    _execute_script("downgrade")
