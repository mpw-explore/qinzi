# app/schemas.py
from datetime import date
from pydantic import BaseModel, field_validator

from app.models.person import Gender
from app.models.relationship import RelationType


class PersonCreate(BaseModel):
    name: str
    gender: Gender = Gender.UNKNOWN
    birth_date: date | None = None
    death_date: date | None = None


class PersonUpdate(BaseModel):
    name: str | None = None
    gender: Gender | None = None
    birth_date: date | None = None
    death_date: date | None = None


class PersonOut(BaseModel):
    id: int
    name: str
    gender: str
    birth_date: date | None
    death_date: date | None

    @field_validator("gender", mode="before")
    @classmethod
    def gender_to_str(cls, v):
        if hasattr(v, "value"):
            return v.value
        return v

    class Config:
        from_attributes = True


class RelationshipCreate(BaseModel):
    from_person_id: int
    to_person_id: int
    relation_type: RelationType
    start_date: date | None = None
    end_date: date | None = None


class RelationshipOut(BaseModel):
    id: int
    from_person_id: int
    to_person_id: int
    relation_type: str
    start_date: date | None
    end_date: date | None

    @field_validator("relation_type", mode="before")
    @classmethod
    def relation_type_to_str(cls, v):
        if hasattr(v, "value"):
            return v.value
        return v

    class Config:
        from_attributes = True
