"""add school and system settings

Revision ID: b2d8e5f1a904
Revises: 4f6a1c9d2e70
Create Date: 2026-12-13 12:20:07.114558

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b2d8e5f1a904'
down_revision: Union[str, Sequence[str], None] = '4f6a1c9d2e70'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('school_settings',
    sa.Column('singleton', sa.Boolean(), server_default='true', nullable=False),
    sa.Column('school_name', sa.String(length=200), nullable=False),
    sa.Column('school_code', sa.String(length=50), nullable=False),
    sa.Column('address', sa.String(length=500), nullable=True),
    sa.Column('phone', sa.String(length=50), nullable=True),
    sa.Column('email', sa.String(length=255), nullable=True),
    sa.Column('currency_code', sa.String(length=3), nullable=False),
    sa.Column('timezone', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.CheckConstraint('singleton', name=op.f('ck_school_settings_singleton')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_school_settings')),
    sa.UniqueConstraint('singleton', name='uq_school_settings_singleton')
    )
    op.create_table('system_settings',
    sa.Column('setting_key', sa.String(length=50), nullable=False),
    sa.Column('setting_value', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('updated_by', sa.Uuid(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_system_settings_updated_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_system_settings')),
    sa.UniqueConstraint('setting_key', name=op.f('uq_system_settings_setting_key'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('system_settings')
    op.drop_table('school_settings')
