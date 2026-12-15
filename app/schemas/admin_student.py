from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field


EARLIEST_DATE_OF_BIRTH = date(1900, 1, 1)


def validate_date_of_birth(value: date) -> date:
    """Catch typing mistakes; parents also sign in with this date."""
    if not EARLIEST_DATE_OF_BIRTH <= value < date.today():
        raise ValueError(
            "Date of birth must be a past date, not before 01-01-1900"
        )
    return value


DateOfBirth = Annotated[date, AfterValidator(validate_date_of_birth)]


class AdminStudentCreate(BaseModel):
    admission_no: str = Field(
        ...,
        min_length=1,
        max_length=50,
    )

    roll_no: str | None = Field(
        default=None,
        max_length=20,
    )

    full_name: str = Field(
        ...,
        min_length=1,
        max_length=150,
    )

    date_of_birth: DateOfBirth

    parent_email: EmailStr | None = None

    gender: str | None = Field(
        default=None,
        max_length=20,
    )

    class_id: int | None = None

    is_active: bool = True


class AdminStudentUpdate(BaseModel):
    admission_no: str = Field(
        ...,
        min_length=1,
        max_length=50,
    )

    roll_no: str | None = Field(
        default=None,
        max_length=20,
    )

    full_name: str = Field(
        ...,
        min_length=1,
        max_length=150,
    )

    date_of_birth: DateOfBirth | None = None

    parent_email: EmailStr | None = None

    gender: str | None = Field(
        default=None,
        max_length=20,
    )

    class_id: int | None = None

    is_active: bool = True


class AdminStudentStatusUpdate(BaseModel):
    is_active: bool
