"""add stored files and person documents

Revision ID: a5e1f2b8c904
Revises: f3b8c1d6a207
Create Date: 2026-12-13 19:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'a5e1f2b8c904'
down_revision: Union[str, Sequence[str], None] = 'f3b8c1d6a207'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'stored_files',
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('storage_key', sa.String(length=500), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=False),
        sa.Column('file_size', sa.BigInteger(), nullable=False),
        sa.Column('checksum', sa.String(length=64), nullable=True),
        sa.Column('uploaded_by', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.CheckConstraint('file_size > 0', name=op.f('ck_stored_files_file_size')),
        sa.ForeignKeyConstraint(
            ['uploaded_by'],
            ['users.id'],
            name=op.f('fk_stored_files_uploaded_by_users'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_stored_files')),
        sa.UniqueConstraint('storage_key', name=op.f('uq_stored_files_storage_key')),
    )
    op.create_index(
        op.f('ix_stored_files_uploaded_by'),
        'stored_files',
        ['uploaded_by'],
        unique=False,
    )
    op.create_table(
        'student_documents',
        sa.Column('student_id', sa.Uuid(), nullable=False),
        sa.Column('stored_file_id', sa.Uuid(), nullable=False),
        sa.Column('document_type', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('uploaded_by', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['stored_file_id'],
            ['stored_files.id'],
            name=op.f('fk_student_documents_stored_file_id_stored_files'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['student_id'],
            ['students.id'],
            name=op.f('fk_student_documents_student_id_students'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['uploaded_by'],
            ['users.id'],
            name=op.f('fk_student_documents_uploaded_by_users'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_student_documents')),
    )
    op.create_index(
        op.f('ix_student_documents_student_id'),
        'student_documents',
        ['student_id'],
        unique=False,
    )
    op.create_table(
        'staff_documents',
        sa.Column('staff_id', sa.Uuid(), nullable=False),
        sa.Column('stored_file_id', sa.Uuid(), nullable=False),
        sa.Column('document_type', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=True),
        sa.Column('uploaded_by', sa.Uuid(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ['staff_id'],
            ['staff.id'],
            name=op.f('fk_staff_documents_staff_id_staff'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['stored_file_id'],
            ['stored_files.id'],
            name=op.f('fk_staff_documents_stored_file_id_stored_files'),
            ondelete='RESTRICT',
        ),
        sa.ForeignKeyConstraint(
            ['uploaded_by'],
            ['users.id'],
            name=op.f('fk_staff_documents_uploaded_by_users'),
            ondelete='RESTRICT',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_staff_documents')),
    )
    op.create_index(
        op.f('ix_staff_documents_staff_id'),
        'staff_documents',
        ['staff_id'],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_staff_documents_staff_id'), table_name='staff_documents')
    op.drop_table('staff_documents')
    op.drop_index(
        op.f('ix_student_documents_student_id'),
        table_name='student_documents',
    )
    op.drop_table('student_documents')
    op.drop_index(op.f('ix_stored_files_uploaded_by'), table_name='stored_files')
    op.drop_table('stored_files')
