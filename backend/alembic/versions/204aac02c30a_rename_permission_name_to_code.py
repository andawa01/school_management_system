"""rename permission name to code

Revision ID: 204aac02c30a
Revises: 272d64b197b8
Create Date: 2026-12-12 13:45:00.000000

"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "204aac02c30a"
down_revision: Union[str, Sequence[str], None] = "272d64b197b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Rename the permissions name column to code."""
    op.alter_column(
        "permissions",
        "name",
        new_column_name="code",
    )
    op.drop_constraint(
        "uq_permissions_name",
        "permissions",
        type_="unique",
    )
    op.create_unique_constraint(
        "uq_permissions_code",
        "permissions",
        ["code"],
    )


def downgrade() -> None:
    """Rename the permissions code column back to name."""
    op.drop_constraint(
        "uq_permissions_code",
        "permissions",
        type_="unique",
    )
    op.alter_column(
        "permissions",
        "code",
        new_column_name="name",
    )
    op.create_unique_constraint(
        "uq_permissions_name",
        "permissions",
        ["name"],
    )
