# app/models/relationship.py
from datetime import date
from sqlalchemy import BigInteger, Date, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base


class RelationType(str, enum.Enum):
    SPOUSE = "SPOUSE"  # 配偶
    BIO_PARENT = "BIO_PARENT"  # 亲生父母
    ADOPT_PARENT = "ADOPT_PARENT"  # 养父母


class Relationship(Base):
    __tablename__ = "relationship"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    from_person_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("person.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_person_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("person.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relation_type: Mapped[RelationType] = mapped_column(Enum(RelationType), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    from_person = relationship("Person", foreign_keys=[from_person_id])
    to_person = relationship("Person", foreign_keys=[to_person_id])

    def __repr__(self) -> str:
        return f"<Relationship({self.from_person_id}-{self.relation_type.value}->{self.to_person_id})>"
