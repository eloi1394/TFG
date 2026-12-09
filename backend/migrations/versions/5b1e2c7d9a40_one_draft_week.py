"""One week being prepared per household, instead of one open week (U2: plan the next week while one runs)

Revision ID: 5b1e2c7d9a40
Revises: 988a4a75777a
Create Date: 2026-12-08

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '5b1e2c7d9a40'
down_revision: Union[str, Sequence[str], None] = '988a4a75777a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.drop_index('uq_week_one_open', sqlite_where=sa.text("status != 'closed'"),
                            postgresql_where=sa.text("status != 'closed'"))
        batch_op.create_index('uq_week_one_draft', ['household_id'], unique=True,
                              sqlite_where=sa.text("status = 'draft'"), postgresql_where=sa.text("status = 'draft'"))


def downgrade() -> None:
    # Fails if a household has more than one open week, which only this revision allows: close them first.
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.drop_index('uq_week_one_draft', sqlite_where=sa.text("status = 'draft'"),
                            postgresql_where=sa.text("status = 'draft'"))
        batch_op.create_index('uq_week_one_open', ['household_id'], unique=True,
                              sqlite_where=sa.text("status != 'closed'"), postgresql_where=sa.text("status != 'closed'"))
