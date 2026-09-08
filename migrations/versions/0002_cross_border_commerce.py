"""cross border commerce schema

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-08 06:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0002'
down_revision: Union[str, None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.add_column(sa.Column('lines', sa.JSON(), nullable=False, server_default='[]'))
        batch_op.add_column(sa.Column('shipping_address', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('subtotal', sa.Numeric(precision=18, scale=4), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('tariff_amount', sa.Numeric(precision=18, scale=4), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('shipping_amount', sa.Numeric(precision=18, scale=4), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('total', sa.Numeric(precision=18, scale=4), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('idempotency_key', sa.String(length=128), nullable=True))
        batch_op.add_column(sa.Column('customs_status', sa.String(length=32), nullable=False, server_default='pending'))
        batch_op.add_column(sa.Column('logistics_status', sa.String(length=32), nullable=False, server_default='pending'))
        batch_op.add_column(sa.Column('tariff_note', sa.String(length=512), nullable=False, server_default=''))
        batch_op.create_index('ix_orders_tenant_idempotency', ['tenant_id', 'idempotency_key'], unique=True)

    op.create_table('carts',
        sa.Column('tenant_id', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.String(length=128), nullable=False),
        sa.Column('lines', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('tenant_id', 'user_id', name=op.f('pk_carts'))
    )


def downgrade() -> None:
    op.drop_table('carts')
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_index('ix_orders_tenant_idempotency')
        batch_op.drop_column('tariff_note')
        batch_op.drop_column('logistics_status')
        batch_op.drop_column('customs_status')
        batch_op.drop_column('idempotency_key')
        batch_op.drop_column('total')
        batch_op.drop_column('shipping_amount')
        batch_op.drop_column('tariff_amount')
        batch_op.drop_column('subtotal')
        batch_op.drop_column('shipping_address')
        batch_op.drop_column('lines')
