"""add departments and staff

Revision ID: f3b8c1d6a207
Revises: e7a2b9c4d113
Create Date: 2026-12-13 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f3b8c1d6a207'
down_revision: Union[str, Sequence[str], None] = 'e7a2b9c4d113'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'departments',
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_departments')),
        sa.UniqueConstraint('name', name=op.f('uq_departments_name')),
    )
    op.create_table(
        'staff',
        sa.Column('person_id', sa.Uuid(), nullable=False),
        sa.Column('employee_number', sa.String(length=40), nullable=False),
        sa.Column('department_id', sa.Uuid(), nullable=True),
        sa.Column('job_title', sa.String(length=100), nullable=False),
        sa.Column('employment_type', sa.String(length=30), server_default='FULL_TIME', nullable=False),
        sa.Column('employment_status', sa.String(length=30), server_default='ACTIVE', nullable=False),
        sa.Column('hire_date', sa.Date(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "employment_type IN ('FULL_TIME', 'PART_TIME', 'CONTRACT', 'VOLUNTEER')",
            name=op.f('ck_staff_employment_type'),
        ),
        sa.CheckConstraint(
            "employment_status IN ('ACTIVE', 'ON_LEAVE', 'SUSPENDED', 'TERMINATED')",
            name=op.f('ck_staff_employment_status'),
        ),
        sa.ForeignKeyConstraint(
            ['department_id'],
            ['departments.id'],
            name=op.f('fk_staff_department_id_departments'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['person_id'],
            ['people.id'],
            name=op.f('fk_staff_person_id_people'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_staff')),
        sa.UniqueConstraint('employee_number', name=op.f('uq_staff_employee_number')),
        sa.UniqueConstraint('person_id', name=op.f('uq_staff_person_id')),
    )
    op.create_index(
        op.f('ix_staff_department_id'),
        'staff',
        ['department_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_staff_department_id'), table_name='staff')
    op.drop_table('staff')
    op.drop_table('departments')
