"""BUG-03: a student's date of birth must be a plausible past date.

The date of birth is also what the parent signs in with, so a mistyped one
silently creates a credential nobody expects.
"""
import uuid
from datetime import date, timedelta

from tests.api_base import ApiTestBase

from app.database import SessionLocal
from app.models.parent_student import ParentStudent
from app.models.student import Student
from app.models.user import User

STUDENTS = "/api/v1/admin/students"
REJECTED = ["2099-01-01", "1899-12-31", "0015-06-01", "2015-02-30", "01-06-2015", ""]


class StudentDateOfBirthTests(ApiTestBase):
    def payload(self, dob, **extra):
        return {
            "admission_no": f"DOB{uuid.uuid4().hex[:10].upper()}",
            "full_name": "Dob Student",
            "date_of_birth": dob,
            "class_id": self.ids["class_a"],
            **extra,
        }

    def create(self, dob, **extra):
        payload = self.payload(dob, **extra)
        resp = self.post(STUDENTS, self.tokens["admin"], json=payload)
        return payload, resp

    def rejected_dates(self):
        today = date.today()
        return REJECTED + [str(today), str(today + timedelta(days=1))]

    def test_valid_dates_are_accepted(self):
        for dob in ("2015-06-01", "1900-01-01", str(date.today() - timedelta(days=1))):
            with self.subTest(dob=dob):
                _, resp = self.create(dob)
                self.assertEqual(resp.status_code, 201, resp.text)

    def test_create_rejects_bad_dates_without_creating_a_login(self):
        for dob in self.rejected_dates():
            with self.subTest(dob=dob):
                payload, resp = self.create(dob)
                self.assertEqual(resp.status_code, 422, resp.text)
                self.assertEqual(
                    resp.json()["detail"][0]["loc"], ["body", "date_of_birth"]
                )
                admission_no = payload["admission_no"]
                with SessionLocal() as db:
                    self.assertFalse(
                        db.query(Student).filter_by(admission_no=admission_no).count()
                    )
                    self.assertFalse(
                        db.query(User)
                        .filter_by(username=f"PARENT_{admission_no}")
                        .count()
                    )

    def test_update_rejects_bad_dates_and_keeps_the_stored_one(self):
        payload, resp = self.create("2015-06-01")
        student_id = resp.json()["data"]["id"]
        url = f"{STUDENTS}/{student_id}"
        for dob in self.rejected_dates():
            with self.subTest(dob=dob):
                resp = self.put(
                    url, self.tokens["admin"], json={**payload, "date_of_birth": dob}
                )
                self.assertEqual(resp.status_code, 422, resp.text)
        with SessionLocal() as db:
            self.assertEqual(db.get(Student, student_id).date_of_birth, date(2015, 6, 1))

        resp = self.put(
            url, self.tokens["admin"], json={**payload, "date_of_birth": "2014-05-02"}
        )
        self.assertEqual(resp.status_code, 200, resp.text)

    def test_update_without_date_of_birth_preserves_existing_value(self):
        payload, created = self.create("2015-06-01")
        self.assertEqual(created.status_code, 201, created.text)
        student_id = created.json()["data"]["id"]
        response = self.put(
            f"/api/v1/admin/students/{student_id}",
            self.tokens["admin"],
            json={key: value for key, value in payload.items() if key != "date_of_birth"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        with SessionLocal() as db:
            self.assertEqual(db.get(Student, student_id).date_of_birth, date(2015, 6, 1))

    def test_range_error_message_is_readable(self):
        _, resp = self.create("2099-01-01")
        self.assertEqual(
            resp.json()["detail"][0]["msg"],
            "Value error, Date of birth must be a past date, not before 01-01-1900",
        )

    def test_parent_login_and_link_still_work(self):
        payload, resp = self.create("2015-06-01")
        data = resp.json()["data"]
        self.assertEqual(data["initial_password"], "01062015")
        self.assertTrue(self.login(payload["admission_no"], "01062015", "PARENT"))
        with SessionLocal() as db:
            self.assertEqual(
                db.query(ParentStudent).filter_by(student_id=data["id"]).count(), 1
            )
