"""BUG-06: duplicate sends with one idempotency key never fail or double up."""
import threading
import unittest
import uuid

from sqlalchemy.orm import Query

from tests.api_base import ApiTestBase

from fastapi.testclient import TestClient
from unittest.mock import patch

from app.database import SessionLocal, engine
from app.main import app
from app.models.email_notification import EmailDelivery, EmailNotificationBatch
from app.models.notification import Notification

SEND = "/api/v1/admin/notifications/send"
WORKERS = 6


class NotificationIdempotencyRaceTests(ApiTestBase):
    @classmethod
    def tearDownClass(cls):
        """Leave no queued email behind for the worker tests."""
        with SessionLocal() as db:
            batch_ids = [
                row.id
                for row in db.query(EmailNotificationBatch.id).filter(
                    EmailNotificationBatch.title.like("Race %")
                )
            ]
            for column in (EmailDelivery.batch_id, EmailNotificationBatch.id):
                db.query(column.class_).filter(column.in_(batch_ids)).delete(
                    synchronize_session=False
                )
            db.query(Notification).filter(Notification.title.like("Race %")).delete(
                synchronize_session=False
            )
            db.commit()
        super().tearDownClass()

    def payload(self, key=None):
        return {
            "target_type": "STUDENTS",
            "student_ids": [self.ids["s1"]],
            "category": "GENERAL",
            "title": f"Race {uuid.uuid4().hex[:8]}",
            "message": "Synthetic message",
            "send_in_app": True,
            "send_email": True,
            "confirmed_email_recipient_count": 1,
            "idempotency_key": key or str(uuid.uuid4()),
        }

    def counts(self, title):
        with SessionLocal() as db:
            batch_ids = [
                row.id
                for row in db.query(EmailNotificationBatch.id).filter_by(title=title)
            ]
            return (
                len(batch_ids),
                db.query(EmailDelivery)
                .filter(EmailDelivery.batch_id.in_(batch_ids))
                .count(),
                db.query(Notification).filter_by(title=title).count(),
            )

    def send_hiding_existing_batch(self, payload):
        """Replay the race: the first lookup runs before the winner commits."""
        real_first = Query.first
        hidden = []

        def first(query):
            entity = query.column_descriptions[0]["entity"]
            if entity is EmailNotificationBatch and not hidden:
                hidden.append(True)
                return None
            return real_first(query)

        with patch.object(Query, "first", first):
            with TestClient(app, raise_server_exceptions=False) as client:
                return client.post(
                    SEND,
                    headers={"Authorization": f"Bearer {self.tokens['admin']}"},
                    json=payload,
                )

    def test_sequential_replay_returns_the_same_batch(self):
        payload = self.payload()
        first = self.post(SEND, self.tokens["admin"], json=payload)
        second = self.post(SEND, self.tokens["admin"], json=payload)
        self.assertEqual((first.status_code, second.status_code), (200, 200))
        self.assertFalse(first.json()["idempotent_replay"])
        self.assertTrue(second.json()["idempotent_replay"])
        self.assertEqual(first.json()["batch_id"], second.json()["batch_id"])
        self.assertEqual(self.counts(payload["title"]), (1, 1, 1))

    def test_key_collision_while_saving_returns_the_winner(self):
        payload = self.payload()
        winner = self.post(SEND, self.tokens["admin"], json=payload)
        loser = self.send_hiding_existing_batch(payload)
        self.assertEqual(loser.status_code, 200, loser.text)
        self.assertTrue(loser.json()["idempotent_replay"])
        self.assertEqual(loser.json()["batch_id"], winner.json()["batch_id"])
        self.assertEqual(self.counts(payload["title"]), (1, 1, 1))

    def test_key_collision_with_different_content_is_409(self):
        payload = self.payload()
        self.post(SEND, self.tokens["admin"], json=payload)
        loser = self.send_hiding_existing_batch({**payload, "message": "Different"})
        self.assertEqual(loser.status_code, 409, loser.text)
        self.assertEqual(self.counts(payload["title"]), (1, 1, 1))

    def test_different_keys_create_separate_batches(self):
        payload = self.payload()
        for _ in range(2):
            resp = self.post(
                SEND,
                self.tokens["admin"],
                json={**payload, "idempotency_key": str(uuid.uuid4())},
            )
            self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.counts(payload["title"]), (2, 2, 2))

    @unittest.skipUnless(
        engine.dialect.name == "mysql", "needs separate connections (MySQL)"
    )
    def test_concurrent_requests_with_one_key(self):
        for _ in range(10):
            payload = self.payload()
            barrier = threading.Barrier(WORKERS)
            responses = []

            def run():
                with TestClient(app, raise_server_exceptions=False) as client:
                    barrier.wait()
                    responses.append(
                        client.post(
                            SEND,
                            headers={
                                "Authorization": f"Bearer {self.tokens['admin']}"
                            },
                            json=payload,
                        )
                    )

            threads = [threading.Thread(target=run) for _ in range(WORKERS)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)

            self.assertEqual([r.status_code for r in responses], [200] * WORKERS)
            self.assertEqual(len({r.json()["batch_id"] for r in responses}), 1)
            self.assertEqual(
                sum(r.json()["idempotent_replay"] for r in responses), WORKERS - 1
            )
            self.assertEqual(self.counts(payload["title"]), (1, 1, 1))


if __name__ == "__main__":
    unittest.main()
