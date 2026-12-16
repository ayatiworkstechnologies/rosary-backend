"""Real SMTP acceptance test using only the isolated synthetic fixture DB."""
import json
import os
import subprocess
import sys
import socket
import time
from datetime import date, timedelta
from datetime import time as clock_time
from pathlib import Path
from unittest.mock import patch

import tests._env  # noqa: F401

from app.database import SessionLocal
from app.models.attendance import Attendance
from app.models.circular import Circular
from app.models.email_notification import EmailDelivery, EmailNotificationBatch
from app.models.exam import Exam
from app.models.exam_schedule import ExamSchedule
from app.models.notification import Notification
from app.models.student_result import StudentResult
from app.models.school_event import SchoolEvent
from app.models.student_fee import StudentFee
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.services.parent_email_service import process_email_queue
from tests.api_base import ApiTestBase


ROOT = Path(__file__).resolve().parents[1]
CAPTURE = ROOT / "scripts" / "auth_smtp_capture.py"
CAPTURE_FILE = ROOT / "e2e_data" / "pytest-smtp-messages.jsonl"


class RealSMTPHomeworkIntegrationTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        # ApiTestBase shares its synthetic database across test classes. Reset
        # prior password-recovery batches before asserting this test's three
        # role-specific deliveries.
        with SessionLocal() as db:
            batches = db.query(EmailNotificationBatch).filter_by(target_type="PASSWORD_RESET").all()
            for batch in batches:
                db.query(EmailDelivery).filter_by(batch_id=batch.id).delete()
                db.delete(batch)
            db.commit()
        CAPTURE_FILE.unlink(missing_ok=True)
        self.capture = subprocess.Popen(
            [sys.executable, str(CAPTURE), "--port", "1026", "--username", "pytest-user", "--password", "pytest-password", "--output", str(CAPTURE_FILE)],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", 1026), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            self.fail("local SMTP capture did not become ready")
        self.assertIsNone(self.capture.poll(), "local SMTP capture exited during startup")

    def tearDown(self):
        if self.capture.poll() is None:
            self.capture.terminate()
            self.capture.wait(timeout=5)
        with SessionLocal() as db:
            batches = db.query(EmailNotificationBatch).filter(
                EmailNotificationBatch.target_type.in_(
                    [
                        "AUTOMATIC_HOMEWORK",
                        "AUTOMATIC_ATTENDANCE",
                        "AUTOMATIC_RESULTS",
                        "AUTOMATIC_CIRCULAR",
                        "AUTOMATIC_EVENT",
                        "AUTOMATIC_FEE_PAYMENT",
                    ]
                )
            ).all()
            for batch in batches:
                db.query(EmailDelivery).filter_by(batch_id=batch.id).delete()
                db.delete(batch)
            db.commit()

    def test_teacher_absence_reaches_authenticated_local_smtp_capture(self):
        """An initial absence is the supported attendance-email condition."""
        attendance_date = date.today() - timedelta(days=500)
        env = {
            "EMAIL_NOTIFICATIONS_ENABLED": "true",
            "EMAIL_ATTENDANCE_NOTIFICATIONS_ENABLED": "true",
            "EMAIL_AUTOMATION_TEST_MODE": "true",
            "EMAIL_ATTENDANCE_TEST_RECIPIENTS": "par_test@example.com",
            "EMAIL_TRANSPORT": "smtp",
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": "1026",
            "SMTP_USERNAME": "pytest-user",
            "SMTP_PASSWORD": "pytest-password",
            "SMTP_FROM_EMAIL": "no-reply@example.com",
            "SMTP_USE_TLS": "false",
            "SMTP_USE_SSL": "false",
        }
        try:
            with patch.dict(os.environ, env, clear=False):
                response = self.post(
                    f"/api/v1/teacher/classes/{self.ids['class_a']}/attendance",
                    self.tokens["teacher"],
                    json={
                        "attendance_date": attendance_date.isoformat(),
                        "records": [{"student_id": self.ids["s1"], "status": "ABSENT"}],
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                with SessionLocal() as db:
                    batch = (
                        db.query(EmailNotificationBatch)
                        .filter_by(category="ATTENDANCE", target_type="AUTOMATIC_ATTENDANCE")
                        .order_by(EmailNotificationBatch.id.desc())
                        .first()
                    )
                    self.assertIsNotNone(batch)
                    delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                    self.assertEqual(delivery.email, "par_test@example.com")
                    result = process_email_queue(db)
                    self.assertEqual(result["sent"], 1)
                    self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
            self.assertIn("Attendance Alert", records[0]["data"])
            self.assertIn("multipart/alternative", records[0]["data"])
        finally:
            with SessionLocal() as db:
                attendance = db.query(Attendance).filter_by(
                    student_id=self.ids["s1"], attendance_date=attendance_date
                ).first()
                if attendance:
                    db.query(Notification).filter_by(
                        reference_id=attendance.id, notification_type="ATTENDANCE"
                    ).delete(synchronize_session=False)
                    db.delete(attendance)
                    db.commit()

    def test_result_publication_reaches_authenticated_local_smtp_capture(self):
        """Only the authorized publication operation releases result mail."""
        schedule_id = result_id = None
        try:
            with SessionLocal() as db:
                exam = db.get(Exam, self.ids["exam2"])
                exam.results_published = False
                schedule = ExamSchedule(exam_id=exam.id, class_id=self.ids["class_a"], subject="SMTP RESULT", exam_date=date.today(), start_time=clock_time(9), end_time=clock_time(10))
                result = StudentResult(student_id=self.ids["s1"], class_id=self.ids["class_a"], exam_id=exam.id, teacher_user_id=self.ids["teacher"], subject="SMTP RESULT", max_marks=100, obtained_marks=80, result_status="PRESENT")
                db.add_all([schedule, result])
                db.commit()
                schedule_id, result_id = schedule.id, result.id
            env = {
                "EMAIL_NOTIFICATIONS_ENABLED": "true",
                "EMAIL_RESULTS_NOTIFICATIONS_ENABLED": "true",
                "EMAIL_AUTOMATION_TEST_MODE": "true",
                "EMAIL_RESULTS_TEST_RECIPIENTS": "par_test@example.com",
                "EMAIL_TRANSPORT": "smtp", "SMTP_HOST": "127.0.0.1",
                "SMTP_PORT": "1026", "SMTP_USERNAME": "pytest-user",
                "SMTP_PASSWORD": "pytest-password", "SMTP_FROM_EMAIL": "no-reply@example.com",
                "SMTP_USE_TLS": "false", "SMTP_USE_SSL": "false",
            }
            with patch.dict(os.environ, env, clear=False):
                response = self.patch(
                    f"/api/v1/admin/exams/{self.ids['exam2']}/publish-results",
                    self.tokens["admin"], json={"results_published": True},
                )
                self.assertEqual(response.status_code, 200, response.text)
                with SessionLocal() as db:
                    batch = (
                        db.query(EmailNotificationBatch)
                        .filter_by(category="RESULTS", target_type="AUTOMATIC_RESULTS")
                        .order_by(EmailNotificationBatch.id.desc()).first()
                    )
                    self.assertIsNotNone(batch)
                    delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                    self.assertEqual(delivery.email, "par_test@example.com")
                    self.assertEqual(process_email_queue(db)["sent"], 1)
                    self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
            self.assertIn("Results Published", records[0]["data"])
            self.assertIn("multipart/alternative", records[0]["data"])
        finally:
            with SessionLocal() as db:
                db.query(Notification).filter_by(
                    notification_type="RESULTS_PUBLISHED", reference_id=self.ids["exam2"]
                ).delete(synchronize_session=False)
                if result_id:
                    db.query(StudentResult).filter_by(id=result_id).delete()
                if schedule_id:
                    db.query(ExamSchedule).filter_by(id=schedule_id).delete()
                exam = db.get(Exam, self.ids["exam2"])
                if exam:
                    exam.results_published = False
                db.commit()

    def test_admin_circular_reaches_authenticated_local_smtp_capture(self):
        title = f"SMTP CIRCULAR {date.today().isoformat()}"
        try:
            env = {"EMAIL_NOTIFICATIONS_ENABLED": "true", "EMAIL_CIRCULAR_NOTIFICATIONS_ENABLED": "true", "EMAIL_AUTOMATION_TEST_MODE": "true", "EMAIL_CIRCULAR_TEST_RECIPIENTS": "par_test@example.com", "EMAIL_TRANSPORT": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1026", "SMTP_USERNAME": "pytest-user", "SMTP_PASSWORD": "pytest-password", "SMTP_FROM_EMAIL": "no-reply@example.com", "SMTP_USE_TLS": "false", "SMTP_USE_SSL": "false"}
            with patch.dict(os.environ, env, clear=False):
                response = self.post("/api/v1/admin/circulars", self.tokens["admin"], json={"title": title, "category": "General", "description": "Synthetic circular", "published_date": date.today().isoformat(), "audience": "CLASS", "class_id": self.ids["class_a"], "created_by": self.ids["admin"], "is_active": True})
                self.assertEqual(response.status_code, 201, response.text)
                with SessionLocal() as db:
                    batch = db.query(EmailNotificationBatch).filter_by(category="CIRCULAR", target_type="AUTOMATIC_CIRCULAR").order_by(EmailNotificationBatch.id.desc()).first()
                    self.assertIsNotNone(batch)
                    delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                    self.assertEqual(delivery.email, "par_test@example.com")
                    self.assertEqual(process_email_queue(db)["sent"], 1)
                    self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
            self.assertIn(title, records[0]["data"])
        finally:
            with SessionLocal() as db:
                row = db.query(Circular).filter_by(title=title).first()
                if row:
                    db.query(Notification).filter_by(reference_id=row.id, notification_type="CIRCULAR").delete(synchronize_session=False)
                    db.delete(row)
                    db.commit()

    def test_admin_event_reaches_authenticated_local_smtp_capture(self):
        title = f"SMTP EVENT {date.today().isoformat()}"
        try:
            env = {"EMAIL_NOTIFICATIONS_ENABLED": "true", "EMAIL_EVENT_NOTIFICATIONS_ENABLED": "true", "EMAIL_AUTOMATION_TEST_MODE": "true", "EMAIL_EVENT_TEST_RECIPIENTS": "par_test@example.com", "EMAIL_TRANSPORT": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1026", "SMTP_USERNAME": "pytest-user", "SMTP_PASSWORD": "pytest-password", "SMTP_FROM_EMAIL": "no-reply@example.com", "SMTP_USE_TLS": "false", "SMTP_USE_SSL": "false"}
            with patch.dict(os.environ, env, clear=False):
                response = self.post("/api/v1/admin/calendar", self.tokens["admin"], json={"title": title, "event_type": "EVENT", "description": "Synthetic event", "start_date": date.today().isoformat(), "audience": "CLASS", "class_id": self.ids["class_a"], "created_by": self.ids["admin"], "is_active": True})
                self.assertEqual(response.status_code, 201, response.text)
                with SessionLocal() as db:
                    batch = db.query(EmailNotificationBatch).filter_by(category="EVENT", target_type="AUTOMATIC_EVENT").order_by(EmailNotificationBatch.id.desc()).first()
                    self.assertIsNotNone(batch)
                    delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                    self.assertEqual(delivery.email, "par_test@example.com")
                    self.assertEqual(process_email_queue(db)["sent"], 1)
                    self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
            self.assertIn(title, records[0]["data"])
        finally:
            with SessionLocal() as db:
                row = db.query(SchoolEvent).filter_by(title=title).first()
                if row:
                    db.query(Notification).filter_by(reference_id=row.id, notification_type="SCHOOL_EVENT").delete(synchronize_session=False)
                    db.delete(row)
                    db.commit()

    def test_fee_payment_increase_reaches_authenticated_local_smtp_capture(self):
        fee_id = None
        original = None
        try:
            with SessionLocal() as db:
                fee = db.query(StudentFee).filter_by(student_id=self.ids["s1"], fee_title="Term 2").one()
                fee_id = fee.id
                original = (fee.paid_amount, fee.paid_date, fee.receipt_no, fee.payment_mode, fee.remarks)
            env = {"EMAIL_NOTIFICATIONS_ENABLED": "true", "EMAIL_FEE_PAYMENT_NOTIFICATIONS_ENABLED": "true", "EMAIL_AUTOMATION_TEST_MODE": "true", "EMAIL_FEE_PAYMENT_TEST_RECIPIENTS": "par_test@example.com", "EMAIL_TRANSPORT": "smtp", "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1026", "SMTP_USERNAME": "pytest-user", "SMTP_PASSWORD": "pytest-password", "SMTP_FROM_EMAIL": "no-reply@example.com", "SMTP_USE_TLS": "false", "SMTP_USE_SSL": "false"}
            payload = {"paid_amount": "100.00", "paid_date": date.today().isoformat(), "receipt_no": "SMTP-TEST-RECEIPT", "payment_mode": "CASH", "remarks": "Synthetic payment"}
            with patch.dict(os.environ, env, clear=False):
                response = self.patch(f"/api/v1/admin/fees/{fee_id}/payment", self.tokens["admin"], json=payload)
                self.assertEqual(response.status_code, 200, response.text)
                with SessionLocal() as db:
                    batch = db.query(EmailNotificationBatch).filter_by(category="FEE_PAYMENT", target_type="AUTOMATIC_FEE_PAYMENT").order_by(EmailNotificationBatch.id.desc()).first()
                    self.assertIsNotNone(batch)
                    delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                    self.assertEqual(delivery.email, "par_test@example.com")
                    self.assertEqual(process_email_queue(db)["sent"], 1)
                    self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
            self.assertIn("Fee Payment Confirmed", records[0]["data"])
        finally:
            if fee_id and original:
                with SessionLocal() as db:
                    db.query(Notification).filter_by(notification_type="FEE_PAYMENT", reference_id=fee_id).delete(synchronize_session=False)
                    fee = db.get(StudentFee, fee_id)
                    if fee:
                        fee.paid_amount, fee.paid_date, fee.receipt_no, fee.payment_mode, fee.remarks = original
                    db.commit()

    def test_eligible_password_resets_reach_authenticated_local_smtp_capture(self):
        """Delivery uses the real reset endpoint and worker; tokens stay out of output."""
        env = {
            "EMAIL_NOTIFICATIONS_ENABLED": "true", "EMAIL_TRANSPORT": "smtp",
            "SMTP_HOST": "127.0.0.1", "SMTP_PORT": "1026",
            "SMTP_USERNAME": "pytest-user", "SMTP_PASSWORD": "pytest-password",
            "SMTP_FROM_EMAIL": "no-reply@example.com", "SMTP_USE_TLS": "false",
            "SMTP_USE_SSL": "false", "PORTAL_URL": "http://127.0.0.1:3100",
        }
        try:
            with SessionLocal() as db:
                db.query(User).filter(User.username.in_(["ADM_TEST", "TEACH_TEST", "PAR_TEST"])).update(
                    {"email_verified_at": date.today()}, synchronize_session=False
                )
                db.commit()
            with patch.dict(os.environ, env, clear=False):
                for identifier, role in (("ADM_TEST", "ADMIN"), ("TESTEMP1", "TEACHER"), ("TESTADM1", "PARENT")):
                    response = self.client.post("/api/v1/auth/password-reset/request", json={"identifier": identifier, "role": role})
                    self.assertEqual(response.status_code, 202, response.text)
                with SessionLocal() as db:
                    deliveries = db.query(EmailDelivery).join(EmailNotificationBatch).filter(
                        EmailNotificationBatch.target_type == "PASSWORD_RESET"
                    ).all()
                    self.assertEqual(len(deliveries), 3)
                    self.assertEqual(process_email_queue(db)["sent"], 3)
                    self.assertTrue(all(db.get(EmailDelivery, item.id).status == "SENT" for item in deliveries))
            records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(records), 3)
            self.assertTrue(all("/reset-password?token=" in item["data"] for item in records))
            self.assertTrue(all("multipart/alternative" in item["data"] for item in records))
        finally:
            with SessionLocal() as db:
                batches = db.query(EmailNotificationBatch).filter_by(target_type="PASSWORD_RESET").all()
                for batch in batches:
                    db.query(EmailDelivery).filter_by(batch_id=batch.id).delete()
                    db.delete(batch)
                db.query(PasswordResetToken).delete()
                db.commit()

    def test_teacher_homework_reaches_authenticated_local_smtp_capture(self):
        env = {
            "EMAIL_NOTIFICATIONS_ENABLED": "true",
            "EMAIL_HOMEWORK_NOTIFICATIONS_ENABLED": "true",
            "EMAIL_AUTOMATION_TEST_MODE": "true",
            "EMAIL_HOMEWORK_TEST_RECIPIENTS": "par_test@example.com",
            "EMAIL_TRANSPORT": "smtp",
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": "1026",
            "SMTP_USERNAME": "pytest-user",
            "SMTP_PASSWORD": "pytest-password",
            "SMTP_FROM_EMAIL": "no-reply@example.com",
            "SMTP_USE_TLS": "false",
            "SMTP_USE_SSL": "false",
        }
        with patch.dict(os.environ, env, clear=False):
            response = self.post(
                f"/api/v1/teacher/classes/{self.ids['class_a']}/homework",
                self.tokens["teacher"],
                json={"subject": "ignored", "title": "SMTP INTEGRATION HOMEWORK", "assigned_date": date.today().isoformat(), "due_date": (date.today() + timedelta(days=2)).isoformat()},
            )
            self.assertEqual(response.status_code, 201, response.text)
            with SessionLocal() as db:
                batch = db.query(EmailNotificationBatch).filter_by(target_type="AUTOMATIC_HOMEWORK").order_by(EmailNotificationBatch.id.desc()).first()
                self.assertIsNotNone(batch)
                delivery = db.query(EmailDelivery).filter_by(batch_id=batch.id).one()
                self.assertEqual(delivery.email, "par_test@example.com")
                result = process_email_queue(db)
                self.assertEqual(result["sent"], 1)
                self.assertEqual(db.get(EmailDelivery, delivery.id).status, "SENT")
        records = [json.loads(line) for line in CAPTURE_FILE.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["recipients"], ["par_test@example.com"])
        self.assertIn("SMTP INTEGRATION HOMEWORK", records[0]["data"])
        self.assertIn("multipart/alternative", records[0]["data"])
