"""Rules shared by the admin and teacher exam schedule endpoints."""
from datetime import date

from fastapi import HTTPException, status

from app.models.exam import Exam


def ensure_exam_date_in_window(exam: Exam, exam_date: date) -> None:
    """Reject a date outside the examination; open-ended exams accept any date."""
    if exam.start_date and exam_date < exam.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam date cannot be before the examination start date",
        )

    if exam.end_date and exam_date > exam.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exam date cannot be after the examination end date",
        )
