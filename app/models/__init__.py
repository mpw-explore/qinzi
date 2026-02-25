# app/models/__init__.py
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.family_closure import FamilyClosure

__all__ = ["Person", "Relationship", "FamilyClosure"]
