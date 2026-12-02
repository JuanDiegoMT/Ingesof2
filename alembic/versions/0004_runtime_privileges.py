"""Harden runtime privileges after separating migration and app roles.

Revision ID: 0004_runtime_privileges
Revises: 0003_sale_payments
"""
from alembic import op

revision = "0004_runtime_privileges"
down_revision = "0003_sale_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Application users can read and record payments, but cannot rewrite or
    # delete the financial ledger directly through the runtime DB credential.
    op.execute("""
        REVOKE DELETE ON TABLE fin.sale_payments FROM agro;
        GRANT SELECT, INSERT ON TABLE fin.sale_payments TO agro;
    """)
    # Schema ownership and DDL privileges belong exclusively to agro_migrator.
    op.execute("""
        REVOKE CREATE ON DATABASE agrodecide FROM agro;
        REVOKE CREATE ON SCHEMA
            iam, farm, crop, monitor, env, iot, calib,
            ops, fin, inv, ai, sync, dq, prototipo
        FROM agro;
        GRANT USAGE ON SCHEMA
            iam, farm, crop, monitor, env, iot, calib,
            ops, fin, inv, ai, sync, dq, prototipo
        TO agro;
    """)


def downgrade() -> None:
    # Restores the pre-hardening payment DML permission. It intentionally
    # does not re-enable schema/database creation for the runtime role.
    op.execute("GRANT DELETE ON TABLE fin.sale_payments TO agro")
