"""Each member's chosen colour (U8: the household page's member colours)

Revision ID: c4d8e2f1a7b3
Revises: 5b1e2c7d9a40
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c4d8e2f1a7b3'
down_revision: Union[str, Sequence[str], None] = '5b1e2c7d9a40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('membership', schema=None) as batch_op:
        batch_op.add_column(sa.Column('color_index', sa.SmallInteger(), nullable=True))
        batch_op.create_check_constraint('ck_membership_color', 'color_index BETWEEN 0 AND 5')


def downgrade() -> None:
    with op.batch_alter_table('membership', schema=None) as batch_op:
        batch_op.drop_constraint('ck_membership_color', type_='check')
        batch_op.drop_column('color_index')
