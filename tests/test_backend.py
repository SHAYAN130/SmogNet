import unittest
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

import backend.main as main
from backend.database import Base, LoginSession, Role, User
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from scripts.promote_admin import promote_user


class SmogNetBackendTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_health_endpoint(self):
        response = self.client.get('/api/health')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.assertEqual(response.json()['data']['status'], 'ok')

    def test_summary_endpoint(self):
        response = self.client.get('/api/summary')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['success'])
        self.assertIn('cities', body['data'])
        self.assertIn('alerts', body['data'])

    def test_city_and_reading_aliases(self):
        cities = self.client.get('/api/cities')
        self.assertEqual(cities.status_code, 200)
        city_id = cities.json()['data'][0]['id']
        latest = self.client.get('/api/readings/latest')
        history = self.client.get('/api/readings/history', params={'city_id': city_id, 'hours': 24})
        self.assertEqual(latest.status_code, 200)
        self.assertEqual(history.status_code, 200)

    def test_ai_and_forecast_routes(self):
        anomalies = self.client.get('/api/ai/anomalies')
        classification = self.client.get('/api/ai/classification')
        forecast = self.client.get('/api/forecast')
        self.assertEqual(anomalies.status_code, 200)
        self.assertEqual(classification.status_code, 200)
        self.assertEqual(forecast.status_code, 200)

    def test_registration_login_first_admin_and_promotion(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            engine = create_engine(
                f"sqlite:///{Path(temp_dir) / 'auth-test.db'}",
                connect_args={"check_same_thread": False},
            )
            Base.metadata.create_all(engine)
            TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
            with TestSession() as db:
                db.add_all([Role(name="User"), Role(name="Admin")])
                db.commit()

            original_session_factory = main.SessionLocal
            main.SessionLocal = TestSession
            try:
                first_client = TestClient(main.app)
                first = first_client.post("/api/auth/register", json={
                    "email": "first@example.test", "password": "first-secure-password"
                })
                self.assertEqual(first.status_code, 200)
                self.assertEqual(first.json()["data"]["role"], "Admin")
                self.assertIn("httponly", first.headers.get("set-cookie", "").lower())
                self.assertTrue(first_client.cookies.get("smognet_csrf"))
                self.assertEqual(first_client.get("/api/admin/statistics").status_code, 200)

                second_client = TestClient(main.app)
                second = second_client.post("/api/auth/register", json={
                    "email": "second@example.test", "password": "second-secure-password"
                })
                self.assertEqual(second.status_code, 200)
                self.assertEqual(second.json()["data"]["role"], "User")
                self.assertEqual(second_client.get("/api/admin/statistics").status_code, 403)

                with TestSession() as db:
                    promote_user(db, "second@example.test")
                    promoted = db.query(User).filter_by(email="second@example.test").one()
                    role = db.get(Role, promoted.role_id)
                    self.assertEqual(role.name, "Admin")

                login_client = TestClient(main.app)
                login = login_client.post("/api/auth/login", json={
                    "email": "second@example.test", "password": "second-secure-password"
                }, headers={"Origin": "http://127.0.0.1:5500"})
                self.assertEqual(login.status_code, 200)
                self.assertEqual(login.json()["data"]["role"], "Admin")
                self.assertEqual(login.headers.get("access-control-allow-origin"), "http://127.0.0.1:5500")
                self.assertEqual(login.headers.get("access-control-allow-credentials"), "true")
                self.assertEqual(login_client.get("/api/auth/me").json()["data"]["role"], "Admin")
                self.assertEqual(login_client.get("/api/admin/statistics").status_code, 200)
                refreshed_client = TestClient(main.app)
                refreshed_client.cookies.set(
                    "smognet_session", login_client.cookies.get("smognet_session")
                )
                refreshed_client.cookies.set(
                    "smognet_csrf", login_client.cookies.get("smognet_csrf")
                )
                self.assertEqual(refreshed_client.get("/api/auth/me").status_code, 200)
                csrf_response = refreshed_client.get("/api/auth/csrf")
                self.assertEqual(csrf_response.status_code, 200)
                rotated_csrf_token = csrf_response.json()["data"]["csrf_token"]
                self.assertEqual(
                    refreshed_client.get("/api/admin/statistics").status_code, 200
                )
                login_client.cookies.set(
                    "smognet_csrf", rotated_csrf_token, domain="testserver.local", path="/"
                )

                old_session_token = login_client.cookies.get("smognet_session")
                csrf_token = login_client.cookies.get("smognet_csrf")
                self.assertEqual(login_client.post("/api/auth/logout").status_code, 403)
                logout = login_client.post(
                    "/api/auth/logout",
                    headers={"X-CSRF-Token": csrf_token},
                )
                self.assertEqual(logout.status_code, 200)
                self.assertEqual(login_client.get("/api/auth/me").status_code, 401)

                stale_client = TestClient(main.app)
                stale_client.cookies.set("smognet_session", old_session_token)
                stale_client.cookies.set("smognet_csrf", csrf_token)
                self.assertEqual(stale_client.get("/api/admin/statistics").status_code, 401)

                relogin = login_client.post("/api/auth/login", json={
                    "email": "second@example.test", "password": "second-secure-password"
                })
                self.assertEqual(relogin.status_code, 200)
                self.assertEqual(login_client.get("/api/admin/statistics").status_code, 200)

                with TestSession() as db:
                    active_session = db.query(LoginSession).filter_by(
                        token_hash=main.token_hash(login_client.cookies.get("smognet_session"))
                    ).one()
                    active_session.expires_at = (
                        main.datetime.now(main.timezone.utc) - main.timedelta(seconds=1)
                    )
                    db.commit()
                expired = login_client.get("/api/auth/me")
                self.assertEqual(expired.status_code, 401)
                self.assertIn("expired", expired.json()["detail"].lower())

                after_expiry_login = login_client.post("/api/auth/login", json={
                    "email": "second@example.test", "password": "second-secure-password"
                })
                self.assertEqual(after_expiry_login.status_code, 200)
                self.assertEqual(login_client.get("/api/admin/statistics").status_code, 200)
            finally:
                main.SessionLocal = original_session_factory
                engine.dispose()


if __name__ == '__main__':
    unittest.main()
