# app/models/person.py
from datetime import date
from sqlalchemy import String, Date, Enum, BigInteger
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.database import Base


class Gender(str, enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class Person(Base):
    __tablename__ = "person"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    gender: Mapped[Gender] = mapped_column(
        Enum(Gender), default=Gender.UNKNOWN, nullable=False
    )
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    death_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    def __repr__(self) -> str:
        return f"<Person(id={self.id}, name={self.name})>"
