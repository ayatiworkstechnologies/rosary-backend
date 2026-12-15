"""Behaviour that only a real MySQL server can prove.

Skipped on SQLite. Run against a disposable server with
ROSARY_TEST_DATABASE_URL=mysql+pymysql://.../rosary_portal_test
"""
import threading
import unittest
import uuid
from datetime import datetime, timedelta, timezone

from tests.api_base import ApiTestBase

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal, engine
from app.models.email_notification import EmailDelivery, EmailNotificationBatch
from app.models.notification import Notification
from app.models.parent_profile import ParentProfile
from app.models.parent_student import ParentStudent
from app.models.teacher_class import TeacherClass
from app.models.teacher_profile import TeacherProfile
from app.models.user import User
from app.services.parent_email_service import MockEmailTransport, process_email_queue


@unittest.skipUnless(engine.dialect.name == "mysql", "MySQL only")
class MySqlIntegrationTests(ApiTestBase):
    def test_teacher_class_assignment_is_null_safe(self):
        admin = self.tokens["admin"]
        with SessionLocal() as db:
            teacher_id = (
                db.query(TeacherProfile.id)
                .filter_by(user_id=self.ids["other_teacher"])
                .scalar()
            )
        base = f"/api/v1/admin/teachers/{teacher_id}/classes"
        created = []
        self.addCleanup(self.remove_assignments, created)

        for subject in (None, f"Subject {uuid.uuid4().hex[:6]}"):
            body = {"class_id": self.ids["class_a"], "subject": subject}
            first = self.post(base, admin, json=body)
            self.assertEqual(first.status_code, 201, first.text)
            created.append(first.json()["data"]["id"])
            self.assertEqual(self.post(base, admin, json=body).status_code, 409)

        # Renaming the second assignment to "no subject" would duplicate the first.
        clash = self.put(f"{base}/{created[1]}", admin, json={"subject": None})
        self.assertEqual(clash.status_code, 409, clash.text)
        same = self.put(
            f"{base}/{created[0]}",
            admin,
            json={"subject": None, "is_class_teacher": True},
        )
        self.assertEqual(same.status_code, 200, same.text)

    @staticmethod
    def remove_assignments(ids):
        with SessionLocal() as db:
            db.query(TeacherClass).filter(TeacherClass.id.in_(ids)).delete()
            db.commit()

    def test_parent_delete_cascades(self):
        admin = self.tokens["admin"]
        created = self.post(
            "/api/v1/admin/parents",
            admin,
            json={
                "name": "Cascade Parent",
                "username": f"CASC{uuid.uuid4().hex[:8]}",
                "password": "Cascade@Test1!",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        profile_id = created.json()["data"]["id"]
        url = f"/api/v1/admin/parents/{profile_id}"
        with SessionLocal() as db:
            user_id = db.get(ParentProfile, profile_id).user_id
            link = ParentStudent(
                parent_user_id=user_id, student_id=self.ids["s1"], relationship="Aunt"
            )
            db.add(link)
            db.add(Notification(user_id=user_id, title="Cascade", message="x"))
            db.commit()
            link_id = link.id

        self.assertEqual(self.delete(url, admin).status_code, 409)
        with SessionLocal() as db:
            db.query(ParentStudent).filter_by(id=link_id).delete()
            db.commit()

        self.assertEqual(self.delete(url, admin).status_code, 200)
        with SessionLocal() as db:
            self.assertIsNone(db.get(User, user_id))
            self.assertIsNone(db.get(ParentProfile, profile_id))
            self.assertEqual(
                db.query(Notification).filter_by(user_id=user_id).count(), 0
            )

    def test_unique_and_foreign_keys_are_enforced(self):
        with SessionLocal() as db:
            rows = (
                ParentStudent(
                    parent_user_id=self.ids["parent"],
                    student_id=self.ids["s1"],
                    relationship="Duplicate",
                ),
                ParentStudent(
                    parent_user_id=99999999,
                    student_id=self.ids["s1"],
                    relationship="Orphan",
                ),
                User(
                    name="Case Clash",
                    username="par_test",
                    password_hash="x",
                    role="PARENT",
                ),
            )
            for row in rows:
                with self.subTest(row=type(row).__name__):
                    db.add(row)
                    with self.assertRaises(IntegrityError):
                        db.flush()
                    db.rollback()

    def test_parallel_workers_send_each_email_once(self):
        past = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        with SessionLocal() as db:
            batches = []
            for _ in range(12):
                batch = EmailNotificationBatch(
                    idempotency_key=str(uuid.uuid4()),
                    request_fingerprint="0" * 64,
                    created_by=self.ids["admin"],
                    target_type="INDIVIDUAL_PARENT",
                    category="GENERAL",
                    recipient_policy="OPTIONAL",
                    title="Worker race",
                    message="Synthetic",
                    send_in_app=False,
                    send_email=True,
                    status="QUEUED",
                    parent_recipient_count=1,
                    email_recipient_count=1,
                )
                db.add(batch)
                db.flush()
                db.add(
                    EmailDelivery(
                        batch_id=batch.id,
                        parent_user_id=self.ids["parent"],
                        email=db.get(User, self.ids["parent"]).email,
                        status="QUEUED",
                        attempt_count=0,
                        max_attempts=3,
                        next_attempt_at=past,
                    )
                )
                batches.append(batch.id)
            db.commit()

        transports = [MockEmailTransport() for _ in range(4)]
        barrier = threading.Barrier(len(transports))
        errors = []

        def work(transport):
            try:
                with SessionLocal() as db:
                    barrier.wait()
                    while process_email_queue(db, transport=transport, limit=2)[
                        "processed"
                    ]:
                        pass
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=work, args=(t,)) for t in transports]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)

        self.assertEqual(errors, [])
        self.assertEqual(sum(len(t.sent) for t in transports), len(batches))
        with SessionLocal() as db:
            states = {
                (row.status, row.attempt_count)
                for row in db.query(EmailDelivery).filter(
                    EmailDelivery.batch_id.in_(batches)
                )
            }
            self.assertEqual(states, {("SENT", 1)})

    def test_failed_write_rolls_back_completely(self):
        with SessionLocal() as db:
            before = db.execute(text("SELECT COUNT(*) FROM users")).scalar()
            db.add(
                User(name="Roll Back", username=f"RB{uuid.uuid4().hex[:8]}",
                     password_hash="x", role="PARENT")
            )
            db.flush()
            with self.assertRaises(IntegrityError):
                db.execute(
                    text("INSERT INTO parent_profiles (user_id) VALUES (99999999)")
                )
            db.rollback()
            self.assertEqual(
                db.execute(text("SELECT COUNT(*) FROM users")).scalar(), before
            )


if __name__ == "__main__":
    unittest.main()
