"""Record when a report worker starts."""

from alembic import op
from sqlalchemy import Column, DateTime


revision = "0003_report_job_started_at"
down_revision = "0002_llm_extraction_source"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reports", Column("started_at", DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("reports", "started_at")
