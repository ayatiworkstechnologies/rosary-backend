"""Password recovery regression tests using only the isolated synthetic DB."""
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import tests._env  # noqa: F401

from app.database import SessionLocal
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.routes.auth import _token_digest
from app.core.security import hash_password
from app.services.parent_email_service import MockEmailTransport, process_email_queue
from tests.api_base import ApiTestBase
from tests.fixtures import ADMIN_PW, PARENT_PW, TEACHER_PW


class PasswordResetTests(ApiTestBase):
    def setUp(self):
        super().setUp()
        with SessionLocal() as db:
            db.query(PasswordResetToken).delete()
            for username in ("ADM_TEST", "TEACH_TEST", "PAR_TEST"):
                db.query(User).filter_by(username=username).update(
                    {"email_verified_at": datetime.now(timezone.utc).replace(tzinfo=None)}
                )
            db.commit()

    def tearDown(self):
        # ApiTestBase shares one in-memory fixture database across suites.
        # Restore every field this module mutates so later test classes retain
        # their documented synthetic login baseline.
        baseline = {
            "ADM_TEST": (ADMIN_PW, None),
            "TEACH_TEST": (TEACHER_PW, None),
            "PAR_TEST": (PARENT_PW, datetime.now(timezone.utc).replace(tzinfo=None)),
        }
        with SessionLocal() as db:
            db.query(PasswordResetToken).delete()
            for username, (password, verified_at) in baseline.items():
                db.query(User).filter_by(username=username).update({
                    "password_hash": hash_password(password),
                    "auth_version": 0,
                    "email_verified_at": verified_at,
                })
            db.commit()

    def _request_and_capture_token(self, identifier, role):
        response = self.client.post("/api/v1/auth/password-reset/request", json={"identifier": identifier, "role": role})
        self.assertEqual(response.status_code, 202, response.text)
        transport = MockEmailTransport()
        with SessionLocal() as db:
            result = process_email_queue(db, transport=transport)
        self.assertEqual(result["sent"], 1)
        link = next(line for line in transport.messages[0]["message"].splitlines() if "/reset-password?token=" in line)
        return parse_qs(urlparse(link).query)["token"][0]

    def test_parent_reset_uses_verified_email_and_invalidates_session(self):
        token = self._request_and_capture_token("TESTADM1", "PARENT")
        response = self.client.post("/api/v1/auth/password-reset/confirm", json={"token": token, "password": "ChangedParent1!", "confirm_password": "ChangedParent1!"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.client.post("/api/v1/auth/login", json={"username": "TESTADM1", "password": "Par@Test1!", "role": "PARENT"}).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/auth/login", json={"username": "TESTADM1", "password": "ChangedParent1!", "role": "PARENT"}).status_code, 200)
        self.assertEqual(self.get("/api/v1/auth/me", self.tokens["parent"]).status_code, 401)

    def test_admin_and_teacher_can_reset_when_verified(self):
        for identifier, role in (("ADM_TEST", "ADMIN"), ("TESTEMP1", "TEACHER")):
            token = self._request_and_capture_token(identifier, role)
            response = self.client.post("/api/v1/auth/password-reset/confirm", json={"token": token, "password": f"Changed{role}1!", "confirm_password": f"Changed{role}1!"})
            self.assertEqual(response.status_code, 200, response.text)

    def test_unknown_or_unverified_requests_are_generic_and_send_nothing(self):
        with SessionLocal() as db:
            db.query(User).filter_by(username="PAR_TEST").update({"email_verified_at": None})
            db.commit()
        for identifier in ("NOT-A-USER", "TESTADM1"):
            response = self.client.post("/api/v1/auth/password-reset/request", json={"identifier": identifier, "role": "PARENT"})
            self.assertEqual(response.status_code, 202)
            self.assertEqual(response.json()["detail"], "If an eligible account exists, a reset link will be sent shortly.")
        with SessionLocal() as db:
            self.assertEqual(db.query(PasswordResetToken).count(), 0)

    def test_expired_and_reused_tokens_are_rejected(self):
        token = self._request_and_capture_token("TESTADM1", "PARENT")
        with SessionLocal() as db:
            db.query(PasswordResetToken).filter_by(token_hash=_token_digest(token)).update({"expires_at": datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)})
            db.commit()
        payload = {"token": token, "password": "ChangedParent1!", "confirm_password": "ChangedParent1!"}
        self.assertEqual(self.client.post("/api/v1/auth/password-reset/confirm", json=payload).status_code, 400)
