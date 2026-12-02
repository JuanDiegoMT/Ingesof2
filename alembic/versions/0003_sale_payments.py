"""Create immutable sale payment records.

Revision ID: 0003_sale_payments
Revises: 0002_prototipo_compat
"""
from alembic import op

revision = "0003_sale_payments"
down_revision = "0002_prototipo_compat"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE fin.sale_payments (
            payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            sale_id BIGINT NOT NULL REFERENCES fin.sales(sale_id) ON DELETE RESTRICT,
            amount NUMERIC(16,2) NOT NULL CHECK (amount > 0),
            payment_date DATE NOT NULL,
            payment_method TEXT NOT NULL CHECK (
                payment_method IN ('cash','bank_transfer','mobile_money','check','other')
            ),
            reference TEXT,
            notes TEXT,
            received_by BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_sale_payments_sale_date
            ON fin.sale_payments(sale_id, payment_date, payment_id);
        GRANT SELECT, INSERT, DELETE ON fin.sale_payments TO agro;
        GRANT USAGE, SELECT, UPDATE ON SEQUENCE fin.sale_payments_payment_id_seq TO agro;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS fin.sale_payments")
