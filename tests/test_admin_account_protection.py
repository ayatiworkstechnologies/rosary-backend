"""BUG-01: admins must never be able to lock the school out of the portal."""
import threading
import unittest
import uuid

from tests.api_base import ApiTestBase

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.database import SessionLocal, engine
from app.main import app
from app.models.user import User

PASSWORD = "Disposable@Test1!"
USERS = "/api/v1/admin/users"


class AdminAccountProtectionTests(ApiTestBase):
    def make_admin(self):
        """Create a disposable admin; returns (id, username, token)."""
        username = f"ADM_{uuid.uuid4().hex[:10].upper()}"
        with SessionLocal() as db:
            user = User(
                name="Disposable Admin",
                username=username,
                password_hash=hash_password(PASSWORD),
                role="ADMIN",
                is_active=True,
            )
            db.add(user)
            db.commit()
            user_id = user.id
        self.addCleanup(self.remove_user, user_id)
        return user_id, username, self.login(username, PASSWORD, "ADMIN")

    @staticmethod
    def remove_user(user_id):
        with SessionLocal() as db:
            db.query(User).filter(User.id == user_id).delete()
            db.commit()

    @staticmethod
    def load(user_id):
        with SessionLocal() as db:
            user = db.get(User, user_id)
            return (user.role, user.is_active) if user else None

    def assert_still_admin(self, user_id, username):
        self.assertEqual(self.load(user_id), ("ADMIN", True))
        token = self.login(username, PASSWORD, "ADMIN")
        self.assertEqual(self.get(USERS, token).status_code, 200)

    def test_admin_cannot_deactivate_self(self):
        uid, username, token = self.make_admin()
        for resp in (
            self.patch(f"{USERS}/{uid}/status", token, json={"is_active": False}),
            self.put(f"{USERS}/{uid}", token, json={"is_active": False}),
        ):
            self.assertEqual(resp.status_code, 409, resp.text)
            self.assertEqual(
                resp.json()["detail"], "You cannot deactivate your own account"
            )
        self.assert_still_admin(uid, username)

    def test_admin_cannot_delete_self(self):
        uid, username, token = self.make_admin()
        resp = self.delete(f"{USERS}/{uid}", token)
        self.assertEqual(resp.status_code, 409, resp.text)
        self.assertEqual(resp.json()["detail"], "You cannot delete your own account")
        self.assert_still_admin(uid, username)

    def test_admin_cannot_demote_self(self):
        uid, username, token = self.make_admin()
        for role in ("PARENT", "TEACHER"):
            resp = self.put(
                f"{USERS}/{uid}", token, json={"name": "Renamed", "role": role}
            )
            self.assertEqual(resp.status_code, 409, resp.text)
            self.assertEqual(
                resp.json()["detail"], "You cannot change your own admin role"
            )
        with SessionLocal() as db:
            # A refused request must not save the harmless fields either.
            self.assertEqual(db.get(User, uid).name, "Disposable Admin")
        self.assert_still_admin(uid, username)

    def test_admin_can_still_edit_own_details(self):
        uid, username, token = self.make_admin()
        resp = self.put(
            f"{USERS}/{uid}",
            token,
            json={
                "name": "New Name",
                "username": username,
                "email": None,
                "role": "ADMIN",
                "is_active": True,
            },
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["name"], "New Name")
        self.assert_still_admin(uid, username)

    def test_last_active_admin_is_protected(self):
        """With every other admin inactive, no request can remove the last one."""
        uid, username, token = self.make_admin()
        with SessionLocal() as db:
            others = [
                row.id
                for row in db.query(User.id).filter(
                    User.role == "ADMIN", User.is_active.is_(True), User.id != uid
                )
            ]
            db.query(User).filter(User.id.in_(others)).update(
                {"is_active": False}, synchronize_session=False
            )
            db.commit()
        try:
            for resp in (
                self.patch(f"{USERS}/{uid}/status", token, json={"is_active": False}),
                self.put(f"{USERS}/{uid}", token, json={"role": "PARENT"}),
                self.delete(f"{USERS}/{uid}", token),
            ):
                self.assertEqual(resp.status_code, 409, resp.text)
            self.assert_still_admin(uid, username)
        finally:
            with SessionLocal() as db:
                db.query(User).filter(User.id.in_(others)).update(
                    {"is_active": True}, synchronize_session=False
                )
                db.commit()

    def test_changes_to_another_admin_still_work(self):
        _, _, token = self.make_admin()

        target, _, _ = self.make_admin()
        for active in (False, True):
            resp = self.patch(
                f"{USERS}/{target}/status", token, json={"is_active": active}
            )
            self.assertEqual(resp.status_code, 200, resp.text)
            self.assertEqual(resp.json()["is_active"], active)

        resp = self.put(f"{USERS}/{target}", token, json={"role": "TEACHER"})
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.load(target), ("TEACHER", True))

        target, _, _ = self.make_admin()
        resp = self.delete(f"{USERS}/{target}", token)
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertIsNone(self.load(target))

    def test_missing_user_is_still_404(self):
        token = self.tokens["admin"]
        self.assertEqual(self.delete(f"{USERS}/99999999", token).status_code, 404)
        self.assertEqual(
            self.patch(
                f"{USERS}/99999999/status", token, json={"is_active": False}
            ).status_code,
            404,
        )

    @unittest.skipUnless(
        engine.dialect.name == "mysql", "needs real row locks (MySQL)"
    )
    def test_concurrent_mutual_removal_keeps_one_admin(self):
        def status(client, uid, headers):
            return client.patch(
                f"{USERS}/{uid}/status", headers=headers, json={"is_active": False}
            )

        def demote(client, uid, headers):
            return client.put(
                f"{USERS}/{uid}", headers=headers, json={"role": "PARENT"}
            )

        def delete(client, uid, headers):
            return client.delete(f"{USERS}/{uid}", headers=headers)

        for action in (status, demote, delete) * 5:
            first, _, first_token = self.make_admin()
            second, _, second_token = self.make_admin()
            barrier = threading.Barrier(2)
            codes = []

            def run(target, token):
                with TestClient(app, raise_server_exceptions=False) as client:
                    barrier.wait()
                    codes.append(
                        action(
                            client, target, {"Authorization": f"Bearer {token}"}
                        ).status_code
                    )

            threads = [
                threading.Thread(target=run, args=(second, first_token)),
                threading.Thread(target=run, args=(first, second_token)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)

            survivors = [
                uid for uid in (first, second) if self.load(uid) == ("ADMIN", True)
            ]
            self.assertEqual(len(survivors), 1, (action.__name__, codes))
            self.assertEqual(codes.count(200), 1, (action.__name__, codes))
            self.assertNotIn(500, codes)


if __name__ == "__main__":
    unittest.main()
