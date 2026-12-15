"""BUG-07: unexpected failures are logged with a traceback, and only there."""
import logging

from tests.api_base import ApiTestBase

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal, get_db
from app.dependencies import get_current_admin
from app.main import app
from app.models.user import User
from app.services.notification_service import _safe

ADMIN = "/api/v1/admin"
LIST_ENDPOINTS = {
    "circulars": "circulars",
    "classes": "classes",
    "dashboard/stats": "dashboard",
    "fees": "fees",
    "parents": "parents",
    "parent-links": "parent_links",
    "calendar": "school_events",
    "students": "students",
    "teachers": "teachers",
}


class BrokenSession:
    """Stands in for a database that fails on first use."""

    def execute(self, *args, **kwargs):
        raise RuntimeError("internal-detail-for-the-log")

    query = execute

    def rollback(self):
        pass


class ErrorLoggingTests(ApiTestBase):
    def break_database(self):
        app.dependency_overrides[get_db] = BrokenSession
        app.dependency_overrides[get_current_admin] = lambda: User(
            id=1, role="ADMIN", is_active=True
        )
        self.addCleanup(app.dependency_overrides.clear)

    def assert_logged_once(self, logs, logger_name):
        errors = [r for r in logs.records if r.levelno >= logging.ERROR]
        self.assertEqual(len(errors), 1, logs.output)
        self.assertEqual(errors[0].name, logger_name)
        self.assertEqual(
            str(errors[0].exc_info[1]), "internal-detail-for-the-log"
        )
        self.assertIsNotNone(errors[0].exc_info[2])

    def test_unexpected_errors_are_logged_and_hidden_from_the_client(self):
        self.break_database()
        for path, module in LIST_ENDPOINTS.items():
            with self.subTest(path=path), self.assertLogs("app", "ERROR") as logs:
                resp = self.get(f"{ADMIN}/{path}")
                self.assertEqual(resp.status_code, 500, resp.text)
                self.assertTrue(resp.json()["detail"].startswith("Failed to"))
                self.assertNotIn("internal-detail", resp.text)
                self.assert_logged_once(logs, f"app.api.v1.admin.{module}")

    def test_write_endpoints_log_too(self):
        self.break_database()
        with self.assertLogs("app", "ERROR") as logs:
            resp = self.patch(f"{ADMIN}/students/1/status", json={"is_active": False})
        self.assertEqual(resp.status_code, 500)
        self.assert_logged_once(logs, "app.api.v1.admin.students")

    def test_expected_errors_keep_their_status_and_are_not_logged(self):
        admin = self.tokens["admin"]
        with self.assertNoLogs("app", "ERROR"):
            for path in ("students", "teachers", "classes", "fees", "circulars"):
                self.assertEqual(
                    self.get(f"{ADMIN}/{path}/99999999", admin).status_code, 404
                )
            duplicate = self.post(
                f"{ADMIN}/students",
                admin,
                json={
                    "admission_no": "TESTADM1",
                    "full_name": "Duplicate",
                    "date_of_birth": "2015-01-01",
                },
            )
            self.assertEqual(duplicate.status_code, 409)
            self.assertEqual(
                self.get(f"{ADMIN}/students", self.tokens["parent"]).status_code, 403
            )

    def test_database_errors_do_not_expose_bound_values(self):
        with SessionLocal() as db, self.assertRaises(SQLAlchemyError) as caught:
            db.execute(
                text("INSERT INTO missing_table VALUES (:value)"),
                {"value": "private-student-value"},
            )
        self.assertNotIn("private-student-value", str(caught.exception))

    def test_notification_side_effect_failure_is_logged(self):
        def fail():
            raise RuntimeError("internal-detail-for-the-log")

        with self.assertLogs("app", "ERROR") as logs:
            _safe(fail, None, "Teacher")
        self.assert_logged_once(logs, "app.services.notification_service")
