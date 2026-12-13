"""add students and admission number counters

Revision ID: d4b1c7e2a950
Revises: c7e3a1f5b920
Create Date: 2026-12-13 16:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'd4b1c7e2a950'
down_revision: Union[str, Sequence[str], None] = 'c7e3a1f5b920'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'admission_number_counters',
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('last_value', sa.Integer(), server_default='0', nullable=False),
        sa.PrimaryKeyConstraint('year', name=op.f('pk_admission_number_counters')),
    )
    op.create_table(
        'students',
        sa.Column('person_id', sa.Uuid(), nullable=False),
        sa.Column('admission_number', sa.String(length=40), nullable=False),
        sa.Column('admission_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=20), server_default='ACTIVE', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'ARCHIVED')",
            name=op.f('ck_students_status'),
        ),
        sa.ForeignKeyConstraint(
            ['person_id'],
            ['people.id'],
            name=op.f('fk_students_person_id_people'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_students')),
        sa.UniqueConstraint('admission_number', name=op.f('uq_students_admission_number')),
        sa.UniqueConstraint('person_id', name=op.f('uq_students_person_id')),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('students')
    op.drop_table('admission_number_counters')
