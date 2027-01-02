"""The week's first planned day, for a week started while under way (polish A4)

Revision ID: e5b1c8d4f2a6
Revises: d7a3f9c2b5e1
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e5b1c8d4f2a6'
down_revision: Union[str, Sequence[str], None] = 'd7a3f9c2b5e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.add_column(sa.Column('first_day', sa.SmallInteger(), server_default='0', nullable=False))


def downgrade() -> None:
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.drop_column('first_day')
