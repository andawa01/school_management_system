import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

BACKUP_TYPES = ("FULL", "INCREMENTAL")
BACKUP_STATUSES = ("PENDING", "RUNNING", "COMPLETED", "FAILED")
RESTORE_TEST_STATUSES = ("PENDING", "PASSED", "FAILED")


class BackupRecord(UUIDPrimaryKeyMixin, Base):
    """One PostgreSQL backup run and the stored artifact.

    The backup service writes this row. The file itself is encrypted and
    stored outside the database.
    """

    __tablename__ = "backup_records"

    backup_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="FULL",
        server_default="FULL",
    )

    storage_location: Mapped[str] = mapped_column(String(500), nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
        index=True,
    )

    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    __table_args__ = (
        CheckConstraint(
            "backup_type IN ('FULL', 'INCREMENTAL')",
            name="backup_type",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'COMPLETED', 'FAILED')",
            name="status",
        ),
    )


class RestoreTestRecord(UUIDPrimaryKeyMixin, Base):
    """One restore drill from a stored backup."""

    __tablename__ = "restore_test_records"

    backup_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("backup_records.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    tested_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    tested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'PASSED', 'FAILED')",
            name="status",
        ),
    )
