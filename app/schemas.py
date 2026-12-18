import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    sessions: int | None
    duration_days: int
    price: int


class ClientCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=5, max_length=20)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Имя не должно быть пустым")
        return value

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"\+?[0-9][0-9 ()-]{3,18}[0-9]", value):
            raise ValueError("Некорректный формат телефона")
        return value


class MembershipCreate(BaseModel):
    plan_id: int = Field(gt=0)


class MembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    plan_id: int
    start_date: date
    end_date: date
    remaining_sessions: int | None


class ClientOut(BaseModel):
    id: int
    name: str
    phone: str
    active_membership: MembershipOut | None


class VisitOut(BaseModel):
    id: int
    visit_date: date
    remaining_sessions: int | None
