import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin


class ResultRevision(UUIDPrimaryKeyMixin, Base):
    """Immutable history of an authorized change to a result.

    Rows are only inserted, never changed or deleted.
    """

    __tablename__ = "result_revisions"

    exam_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("exam_results.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    previous_marks: Mapped[int] = mapped_column(Integer, nullable=False)

    new_marks: Mapped[int] = mapped_column(Integer, nullable=False)

    previous_grade: Mapped[str | None] = mapped_column(String(10), nullable=True)

    new_grade: Mapped[str | None] = mapped_column(String(10), nullable=True)

    previous_points: Mapped[int | None] = mapped_column(Integer, nullable=True)

    new_points: Mapped[int | None] = mapped_column(Integer, nullable=True)

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    authorized_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
