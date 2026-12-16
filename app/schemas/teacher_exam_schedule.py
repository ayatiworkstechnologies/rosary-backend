from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TeacherExamScheduleCreate(BaseModel):
    class_id: int = Field(gt=0)
    exam_id: int = Field(gt=0)
    subject: str = Field(min_length=1, max_length=100)
    exam_date: date
    start_time: time
    end_time: time
    room: str | None = Field(default=None, max_length=100)
    instructions: str | None = Field(default=None, max_length=500)

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="after")
    def validate_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class TeacherExamScheduleUpdate(BaseModel):
    # Omitted means unchanged; an explicit null would otherwise reach the
    # date-window comparison and become a 500.
    exam_date: date | None = Field(default=None, validate_default=False)
    start_time: time | None = None
    end_time: time | None = None
    room: str | None = Field(default=None, max_length=100)
    instructions: str | None = Field(default=None, max_length=500)

    model_config = ConfigDict(str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def reject_null_exam_date(cls, value):
        if isinstance(value, dict) and "exam_date" in value and value["exam_date"] is None:
            raise ValueError("exam_date cannot be null; omit it to leave it unchanged")
        return value

    @model_validator(mode="after")
    def validate_times(self):
        if (
            self.start_time is not None
            and self.end_time is not None
            and self.end_time <= self.start_time
        ):
            raise ValueError("End time must be after start time")
        return self
