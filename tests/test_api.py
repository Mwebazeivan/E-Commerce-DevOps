import json
import os
import sqlite3
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

_TEST_DIRECTORY = tempfile.TemporaryDirectory(prefix="kijani-store-tests-")
os.environ["DATABASE_PATH"] = os.path.join(_TEST_DIRECTORY.name, "test.sqlite3")

from app.main import DATABASE_PATH, PRODUCTS, StoreHandler, orders, state_lock


class StoreApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), StoreHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        with state_lock:
            orders.clear()
            PRODUCTS["coffee"]["stock"] = 20
            PRODUCTS["tea"]["stock"] = 15
            PRODUCTS["mug"]["stock"] = 30
        with sqlite3.connect(DATABASE_PATH) as connection:
            connection.execute("DELETE FROM sessions")
            connection.execute("DELETE FROM users")
        status, _, set_cookie, _ = self.request_raw(
            "POST",
            "/api/auth/register",
            {"username": "shopper", "password": "secure-test-password"},
        )
        self.assertEqual(status, 201)
        self.auth_cookie = set_cookie.split(";", 1)[0]

    def request(self, method, path, payload=None):
        status, _, _, body = self.request_raw(
            method, path, payload, {"Cookie": self.auth_cookie}
        )
        return status, json.loads(body)

    def request_raw(self, method, path, payload=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        body = json.dumps(payload) if payload is not None else None
        request_headers = {"Content-Type": "application/json"} if body else {}
        request_headers.update(headers or {})
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        result = (
            response.status,
            response.getheader("Content-Type"),
            response.getheader("Set-Cookie"),
            response.read(),
        )
        connection.close()
        return result

    def test_registration_login_and_logout(self):
        registration = {
            "username": "newcustomer",
            "password": "long-enough-password",
        }
        status, _, set_cookie, body = self.request_raw(
            "POST", "/api/auth/register", registration
        )
        self.assertEqual(status, 201)
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("SameSite=Lax", set_cookie)
        self.assertEqual(json.loads(body)["user"]["username"], "newcustomer")

        with sqlite3.connect(DATABASE_PATH) as connection:
            stored_hash = connection.execute(
                "SELECT password_hash FROM users WHERE username = ?",
                ("newcustomer",),
            ).fetchone()[0]
        self.assertNotEqual(stored_hash, registration["password"])
        self.assertTrue(stored_hash.startswith("pbkdf2_sha256$"))

        cookie = set_cookie.split(";", 1)[0]
        status, _, _, body = self.request_raw(
            "GET", "/api/auth/me", headers={"Cookie": cookie}
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["user"]["username"], "newcustomer")

        status, _, login_cookie, _ = self.request_raw(
            "POST",
            "/api/auth/login",
            {"username": "newcustomer", "password": registration["password"]},
        )
        self.assertEqual(status, 200)
        self.assertTrue(login_cookie)

        status, _, _, body = self.request_raw(
            "POST", "/api/auth/logout", headers={"Cookie": login_cookie.split(";", 1)[0]}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            self.request_raw(
                "GET", "/api/auth/me", headers={"Cookie": login_cookie.split(";", 1)[0]}
            )[0],
            401,
        )

    def test_authentication_is_required_for_store_apis(self):
        self.assertEqual(self.request_raw("GET", "/api/products")[0], 401)
        self.assertEqual(
            self.request_raw(
                "GET",
                "/api/auth/me",
                headers={"Cookie": "kijani_session=malformed-token"},
            )[0],
            401,
        )
        self.assertEqual(
            self.request_raw(
                "POST", "/api/orders", {"product_id": "coffee", "quantity": 1}
            )[0],
            401,
        )
        self.assertEqual(
            self.request_raw(
                "POST",
                "/api/auth/login",
                {"username": "shopper", "password": "incorrect-password"},
            )[0],
            401,
        )

    def test_registration_rejects_weak_password_and_duplicate_username(self):
        self.assertEqual(
            self.request_raw(
                "POST", "/api/auth/register", {"username": "newbie", "password": "short"}
            )[0],
            400,
        )
        self.assertEqual(
            self.request_raw(
                "POST",
                "/api/auth/register",
                {"username": "bad_name", "password": "secure-test-password"},
            )[0],
            400,
        )
        self.assertEqual(
            self.request_raw(
                "POST",
                "/api/auth/register",
                {"username": "shopper", "password": "secure-test-password"},
            )[0],
            409,
        )

    def test_health_and_product_catalog(self):
        self.assertEqual(self.request("GET", "/healthz")[0], 200)
        self.assertEqual(self.request("GET", "/readyz")[0], 200)
        status, body = self.request("GET", "/api/products")
        self.assertEqual(status, 200)
        self.assertIn("coffee", body["products"])

    def test_dashboard_and_assets_are_served(self):
        expected = {
            "/": ("text/html", b"Kijani Market"),
            "/assets/styles.css": ("text/css", b"--forest"),
            "/assets/app.js": ("text/javascript", b"/api/products"),
        }
        for path, (content_type, marker) in expected.items():
            with self.subTest(path=path):
                status, actual_type, _, body = self.request_raw("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content_type, actual_type)
                self.assertIn(marker, body)

    def test_order_decrements_stock_and_returns_total(self):
        status, body = self.request(
            "POST", "/api/orders", {"product_id": "coffee", "quantity": 2}
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["order"]["total"], 25.0)
        self.assertEqual(self.request("GET", "/api/products")[1]["products"]["coffee"]["stock"], 18)

    def test_rejects_invalid_and_overstock_orders(self):
        self.assertEqual(
            self.request("POST", "/api/orders", {"product_id": "coffee", "quantity": 0})[0],
            400,
        )
        self.assertEqual(
            self.request("POST", "/api/orders", {"product_id": "coffee", "quantity": 21})[0],
            409,
        )

    def test_unknown_product_is_rejected(self):
        status, body = self.request(
            "POST", "/api/orders", {"product_id": "unknown", "quantity": 1}
        )
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "product not found")

    def test_unknown_routes_return_not_found(self):
        self.assertEqual(self.request("GET", "/missing")[0], 404)


if __name__ == "__main__":
    unittest.main()
