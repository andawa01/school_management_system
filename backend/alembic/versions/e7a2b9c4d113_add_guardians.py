"""add guardians and student-guardian links

Revision ID: e7a2b9c4d113
Revises: d4b1c7e2a950
Create Date: 2026-12-13 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e7a2b9c4d113'
down_revision: Union[str, Sequence[str], None] = 'd4b1c7e2a950'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'guardians',
        sa.Column('person_id', sa.Uuid(), nullable=False),
        sa.Column('occupation', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['person_id'],
            ['people.id'],
            name=op.f('fk_guardians_person_id_people'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_guardians')),
        sa.UniqueConstraint('person_id', name=op.f('uq_guardians_person_id')),
    )
    op.create_table(
        'student_guardians',
        sa.Column('student_id', sa.Uuid(), nullable=False),
        sa.Column('guardian_id', sa.Uuid(), nullable=False),
        sa.Column('relationship', sa.String(length=50), nullable=False),
        sa.Column('is_primary', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('is_emergency_contact', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('can_receive_notifications', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['guardian_id'],
            ['guardians.id'],
            name=op.f('fk_student_guardians_guardian_id_guardians'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['student_id'],
            ['students.id'],
            name=op.f('fk_student_guardians_student_id_students'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_student_guardians')),
        sa.UniqueConstraint(
            'student_id',
            'guardian_id',
            name='uq_student_guardians_student_id_guardian_id',
        ),
    )
    op.create_index(
        op.f('ix_student_guardians_guardian_id'),
        'student_guardians',
        ['guardian_id'],
        unique=False,
    )
    op.create_index(
        op.f('ix_student_guardians_student_id'),
        'student_guardians',
        ['student_id'],
        unique=False,
    )
    op.create_index(
        'uq_student_guardians_one_primary',
        'student_guardians',
        ['student_id'],
        unique=True,
        postgresql_where=sa.text('is_primary'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('uq_student_guardians_one_primary', table_name='student_guardians')
    op.drop_index(
        op.f('ix_student_guardians_student_id'),
        table_name='student_guardians',
    )
    op.drop_index(
        op.f('ix_student_guardians_guardian_id'),
        table_name='student_guardians',
    )
    op.drop_table('student_guardians')
    op.drop_table('guardians')
