import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.identity import Person
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Guardian(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A guardian linked to one person.

    Guardians have no login account and no portal access in Version 1.
    """

    __tablename__ = "guardians"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("people.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )

    occupation: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    person: Mapped[Person] = relationship(lazy="joined")
