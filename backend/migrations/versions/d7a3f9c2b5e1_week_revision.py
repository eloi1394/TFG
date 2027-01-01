"""The week's revision, so an outdated plan can't be saved or confirmed (R1, CA3 feedback)

Revision ID: d7a3f9c2b5e1
Revises: c4d8e2f1a7b3
Create Date: 2027-01-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd7a3f9c2b5e1'
down_revision: Union[str, Sequence[str], None] = 'c4d8e2f1a7b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.add_column(sa.Column('revision', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    with op.batch_alter_table('week', schema=None) as batch_op:
        batch_op.drop_column('revision')
