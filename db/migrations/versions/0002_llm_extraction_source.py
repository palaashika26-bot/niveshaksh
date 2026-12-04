"""Catalogue unverified LLM extraction as T5."""

from alembic import op


revision = "0002_llm_extraction_source"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO data_sources (code, name, source_type, tier) "
        "VALUES ('llm_extraction', 'LLM extraction (unverified)', 'llm_extraction', 'T5')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM data_sources WHERE code = 'llm_extraction'")
