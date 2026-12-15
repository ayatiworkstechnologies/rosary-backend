"""BUG-02: admin and teacher schedules share one examination-window rule."""
import itertools
from datetime import date, timedelta

from tests.api_base import ApiTestBase

from app.database import SessionLocal
from app.models.exam import Exam
from app.models.exam_schedule import ExamSchedule

START = date(2027, 2, 1)
END = date(2027, 2, 10)
BEFORE = "Exam date cannot be before the examination start date"
AFTER = "Exam date cannot be after the examination end date"
DAY = timedelta(days=1)


class ExamScheduleWindowTests(ApiTestBase):
    PATHS = {
        "admin": "/api/v1/admin/exam-schedules",
        "teacher": "/api/v1/teacher/exam-schedule",
    }

    def setUp(self):
        self.exam_id = self.make_exam(START, END)

    def make_exam(self, start, end):
        with SessionLocal() as db:
            exam = Exam(name="Window Exam", start_date=start, end_date=end)
            db.add(exam)
            db.commit()
            exam_id = exam.id
        self.addCleanup(self.remove_exam, exam_id)
        return exam_id

    @staticmethod
    def remove_exam(exam_id):
        with SessionLocal() as db:
            db.query(ExamSchedule).filter(ExamSchedule.exam_id == exam_id).delete()
            db.query(Exam).filter(Exam.id == exam_id).delete()
            db.commit()

    def create(self, role, exam_date, exam_id=None):
        return self.post(
            self.PATHS[role],
            self.tokens[role],
            json={
                "exam_id": exam_id or self.exam_id,
                "class_id": self.ids["class_a"],
                "subject": "Mathematics",
                "exam_date": str(exam_date),
                "start_time": "10:00",
                "end_time": "11:00",
            },
        )

    def clear_schedules(self):
        with SessionLocal() as db:
            db.query(ExamSchedule).filter(
                ExamSchedule.exam_id == self.exam_id
            ).delete()
            db.commit()

    def assert_refused(self, resp, message):
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertEqual(resp.json()["detail"], message)

    def test_create_accepts_inside_and_boundary_dates(self):
        for role, day in itertools.product(
            self.PATHS, (START, START + 4 * DAY, END)
        ):
            with self.subTest(role=role, day=day):
                self.assertIn(self.create(role, day).status_code, (200, 201))
                self.clear_schedules()

    def test_create_rejects_dates_outside_window(self):
        for role in self.PATHS:
            with self.subTest(role=role):
                self.assert_refused(self.create(role, START - DAY), BEFORE)
                self.assert_refused(self.create(role, END + DAY), AFTER)

    def test_update_rejects_dates_outside_window(self):
        for role, path in self.PATHS.items():
            with self.subTest(role=role):
                schedule_id = self.create(role, START).json()["id"]
                url = f"{path}/{schedule_id}"
                token = self.tokens[role]
                self.assert_refused(
                    self.put(url, token, json={"exam_date": str(START - DAY)}), BEFORE
                )
                self.assert_refused(
                    self.put(url, token, json={"exam_date": str(END + DAY)}), AFTER
                )
                ok = self.put(url, token, json={"exam_date": str(END)})
                self.assertEqual(ok.status_code, 200, ok.text)
                self.clear_schedules()

    def test_unknown_exam_is_404(self):
        for role in self.PATHS:
            with self.subTest(role=role):
                self.assertEqual(
                    self.create(role, START, exam_id=99999999).status_code, 404
                )

    def test_exam_without_dates_accepts_any_date(self):
        open_exam = self.make_exam(None, None)
        resp = self.create("admin", START - 400 * DAY, exam_id=open_exam)
        self.assertEqual(resp.status_code, 201, resp.text)

    def test_admin_moving_schedule_to_another_exam_checks_its_window(self):
        later = self.make_exam(END + 30 * DAY, END + 40 * DAY)
        schedule_id = self.create("admin", START).json()["id"]
        url = f"{self.PATHS['admin']}/{schedule_id}"
        self.assert_refused(
            self.put(url, self.tokens["admin"], json={"exam_id": later}), BEFORE
        )

    def test_admin_can_edit_other_fields_of_an_older_out_of_window_schedule(self):
        """Rows saved before this rule stay editable while the date is unchanged."""
        schedule_id = self.create("admin", END).json()["id"]
        with SessionLocal() as db:
            db.get(Exam, self.exam_id).end_date = END - DAY
            db.commit()
        resp = self.put(
            f"{self.PATHS['admin']}/{schedule_id}",
            self.tokens["admin"],
            json={"exam_date": str(END), "room": "Hall 2"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["room"], "Hall 2")
