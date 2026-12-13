"""add academic structure

Revision ID: c7e3a1f5b920
Revises: b2d8e5f1a904
Create Date: 2026-12-13 13:41:52.204117

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c7e3a1f5b920'
down_revision: Union[str, Sequence[str], None] = 'b2d8e5f1a904'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('academic_years',
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='PLANNED', nullable=False),
    sa.Column('is_current', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('PLANNED', 'ACTIVE', 'CLOSED')", name=op.f('ck_academic_years_status')),
    sa.CheckConstraint('end_date > start_date', name=op.f('ck_academic_years_date_order')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_academic_years')),
    sa.UniqueConstraint('name', name=op.f('uq_academic_years_name'))
    )
    op.create_index('uq_academic_years_current', 'academic_years', ['is_current'], unique=True, postgresql_where=sa.text('is_current'))
    op.create_table('grade_levels',
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('sequence', sa.SmallInteger(), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('sequence >= 1', name=op.f('ck_grade_levels_sequence')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_grade_levels')),
    sa.UniqueConstraint('code', name=op.f('uq_grade_levels_code')),
    sa.UniqueConstraint('name', name=op.f('uq_grade_levels_name')),
    sa.UniqueConstraint('sequence', name=op.f('uq_grade_levels_sequence'))
    )
    op.create_table('rooms',
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(length=20), server_default='AVAILABLE', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('capacity IS NULL OR capacity > 0', name=op.f('ck_rooms_capacity')),
    sa.CheckConstraint("status IN ('AVAILABLE', 'MAINTENANCE', 'CLOSED')", name=op.f('ck_rooms_status')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rooms')),
    sa.UniqueConstraint('name', name=op.f('uq_rooms_name'))
    )
    op.create_table('subjects',
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_subjects')),
    sa.UniqueConstraint('code', name=op.f('uq_subjects_code'))
    )
    op.create_table('academic_terms',
    sa.Column('academic_year_id', sa.Uuid(), nullable=False),
    sa.Column('term_number', sa.SmallInteger(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='PLANNED', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint("status IN ('PLANNED', 'ACTIVE', 'CLOSED')", name=op.f('ck_academic_terms_status')),
    sa.CheckConstraint('end_date > start_date', name=op.f('ck_academic_terms_date_order')),
    sa.CheckConstraint('term_number >= 1', name=op.f('ck_academic_terms_term_number')),
    sa.ForeignKeyConstraint(['academic_year_id'], ['academic_years.id'], name=op.f('fk_academic_terms_academic_year_id_academic_years'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_academic_terms')),
    sa.UniqueConstraint('academic_year_id', 'term_number', name='uq_academic_terms_academic_year_id_term_number')
    )
    op.create_index(op.f('ix_academic_terms_academic_year_id'), 'academic_terms', ['academic_year_id'], unique=False)
    op.create_table('class_sections',
    sa.Column('grade_level_id', sa.Uuid(), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('capacity IS NULL OR capacity > 0', name=op.f('ck_class_sections_capacity')),
    sa.ForeignKeyConstraint(['grade_level_id'], ['grade_levels.id'], name=op.f('fk_class_sections_grade_level_id_grade_levels'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_class_sections')),
    sa.UniqueConstraint('code', name=op.f('uq_class_sections_code'))
    )
    op.create_index(op.f('ix_class_sections_grade_level_id'), 'class_sections', ['grade_level_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_class_sections_grade_level_id'), table_name='class_sections')
    op.drop_table('class_sections')
    op.drop_index(op.f('ix_academic_terms_academic_year_id'), table_name='academic_terms')
    op.drop_table('academic_terms')
    op.drop_table('subjects')
    op.drop_table('rooms')
    op.drop_table('grade_levels')
    op.drop_index('uq_academic_years_current', table_name='academic_years')
    op.drop_table('academic_years')
