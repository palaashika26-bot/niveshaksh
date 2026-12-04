"""Preserve seed precision and record exact evidence locators."""

from alembic import op
from sqlalchemy import Column, Date, Numeric, Text


revision = "0004_research_provenance"
down_revision = "0003_report_job_started_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("fund_nav", "nav", type_=Numeric(15, 5))
    op.alter_column("anomalies", "value", type_=Numeric())
    op.alter_column("company_documents", "publication_date", nullable=True)
    op.add_column("company_documents", Column("publication_date_label", Text))
    op.add_column("financial_metrics", Column("filed_location", Text))
    op.add_column("fund_schemes", Column("official_nav", Numeric(15, 5)))
    op.add_column("fund_schemes", Column("official_nav_date", Date))
    op.add_column("fund_schemes", Column("official_nav_source", Text))


def downgrade() -> None:
    op.drop_column("fund_schemes", "official_nav_source")
    op.drop_column("fund_schemes", "official_nav_date")
    op.drop_column("fund_schemes", "official_nav")
    op.drop_column("financial_metrics", "filed_location")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT FROM company_documents WHERE publication_date IS NULL) THEN
                RAISE EXCEPTION 'Revision 0003 requires a known publication date for every document';
            END IF;
        END $$
    """)
    op.drop_column("company_documents", "publication_date_label")
    op.alter_column("company_documents", "publication_date", nullable=False)
    op.alter_column("anomalies", "value", type_=Numeric(14, 6))
    op.alter_column("fund_nav", "nav", type_=Numeric(14, 4))
