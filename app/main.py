#!/usr/bin/env python3
"""Small standard-library HTTP API for an e-commerce deployment exercise."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse


WEB_ROOT = Path(__file__).resolve().parent.parent / "web"
DATABASE_PATH = Path(
    os.getenv(
        "DATABASE_PATH",
        str(Path.home() / ".local" / "share" / "kijani-store" / "store.sqlite3"),
    )
)
COOKIE_NAME = "kijani_session"
SESSION_TTL_SECONDS = 12 * 60 * 60
PASSWORD_ITERATIONS = 310_000
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9]{3,32}\Z")
SESSION_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/assets/styles.css": ("assets/styles.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("assets/app.js", "text/javascript; charset=utf-8"),
}
PRODUCTS = {
    "coffee": {"name": "Roasted Coffee", "price": 12.5, "stock": 20},
    "tea": {"name": "Green Tea", "price": 8.0, "stock": 15},
    "mug": {"name": "Ceramic Mug", "price": 6.25, "stock": 30},
}
orders = []
state_lock = Lock()


@contextmanager
def database_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=10)
    os.chmod(DATABASE_PATH, 0o600)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    with database_connection() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS sessions_expires_at ON sessions(expires_at)"
        )


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password, encoded_hash):
    try:
        algorithm, iterations_text, salt_text, digest_text = encoded_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = base64.urlsafe_b64decode(salt_text)
        expected_digest = base64.urlsafe_b64decode(digest_text)
    except (ValueError, TypeError):
        return False
    actual_digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(actual_digest, expected_digest)


def session_token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


initialize_database()


class StoreHandler(BaseHTTPRequestHandler):
    server_version = "KijaniStore/1.2"

    def _send_bytes(self, status, content_type, body, extra_headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for name, value in extra_headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, payload, extra_headers=()):
        body = json.dumps(payload).encode("utf-8")
        return self._send_bytes(
            status, "application/json; charset=utf-8", body, extra_headers
        )

    def _send_static(self, path):
        filename, content_type = STATIC_FILES[path]
        body = (WEB_ROOT / filename).read_bytes()
        return self._send_bytes(200, content_type, body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 4096:
            raise ValueError("request body must be between 1 and 4096 bytes")
        request = json.loads(self.rfile.read(length))
        if not isinstance(request, dict):
            raise ValueError("request body must be a JSON object")
        return request

    def _session_token(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        morsel = cookies.get(COOKIE_NAME)
        token = morsel.value if morsel else None
        return token if token and SESSION_TOKEN_PATTERN.fullmatch(token) else None

    def _current_user(self):
        token = self._session_token()
        if not token:
            return None
        token_hash = session_token_hash(token)
        now = int(time.time())
        with database_connection() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.username, sessions.expires_at
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if row is None:
                return None
            if row["expires_at"] <= now:
                connection.execute(
                    "DELETE FROM sessions WHERE token_hash = ?", (token_hash,)
                )
                return None
            return {"id": row["id"], "username": row["username"]}

    def _cookie_header(self, token, max_age):
        attributes = [
            "{}={}".format(COOKIE_NAME, token),
            "Path=/",
            "HttpOnly",
            "SameSite=Lax",
            "Max-Age={}".format(max_age),
        ]
        if COOKIE_SECURE:
            attributes.append("Secure")
        return "; ".join(attributes)

    def _handle_register(self):
        try:
            request = self._read_json()
        except (json.JSONDecodeError, ValueError, TypeError) as error:
            return self._send_json(400, {"error": str(error)})

        username = request.get("username")
        password = request.get("password")
        if not isinstance(username, str) or not USERNAME_PATTERN.fullmatch(username):
            return self._send_json(
                400,
                {"error": "username must be 3-32 letters or numbers"},
            )
        if not isinstance(password, str) or not 12 <= len(password) <= 128:
            return self._send_json(
                400, {"error": "password must be between 12 and 128 characters"}
            )

        token = secrets.token_urlsafe(32)
        now = int(time.time())
        try:
            with database_connection() as connection:
                cursor = connection.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, hash_password(password)),
                )
                user_id = cursor.lastrowid
                connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
                connection.execute(
                    "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                    (session_token_hash(token), user_id, now + SESSION_TTL_SECONDS),
                )
        except sqlite3.IntegrityError:
            return self._send_json(409, {"error": "username is already registered"})

        return self._send_json(
            201,
            {"user": {"username": username}},
            (("Set-Cookie", self._cookie_header(token, SESSION_TTL_SECONDS)),),
        )

    def _handle_login(self):
        try:
            request = self._read_json()
        except (json.JSONDecodeError, ValueError, TypeError) as error:
            return self._send_json(400, {"error": str(error)})

        username = request.get("username")
        password = request.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return self._send_json(400, {"error": "username and password are required"})
        if len(password) > 128:
            return self._send_json(400, {"error": "password must be at most 128 characters"})

        now = int(time.time())
        with database_connection() as connection:
            row = connection.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            if row is None or not verify_password(password, row["password_hash"]):
                return self._send_json(401, {"error": "invalid username or password"})
            token = secrets.token_urlsafe(32)
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
            connection.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (session_token_hash(token), row["id"], now + SESSION_TTL_SECONDS),
            )

        return self._send_json(
            200,
            {"user": {"username": row["username"]}},
            (("Set-Cookie", self._cookie_header(token, SESSION_TTL_SECONDS)),),
        )

    def _handle_logout(self):
        token = self._session_token()
        if token:
            with database_connection() as connection:
                connection.execute(
                    "DELETE FROM sessions WHERE token_hash = ?",
                    (session_token_hash(token),),
                )
        return self._send_json(
            200,
            {"status": "signed out"},
            (("Set-Cookie", self._cookie_header("", 0)),),
        )

    def do_GET(self):
        path = urlparse(self.path).path
        if path in STATIC_FILES:
            return self._send_static(path)
        if path == "/healthz":
            return self._send_json(200, {"status": "ok"})
        if path == "/readyz":
            try:
                with database_connection() as connection:
                    connection.execute("SELECT 1").fetchone()
            except sqlite3.Error as error:
                print("Readiness database check failed: {}".format(error), flush=True)
                return self._send_json(503, {"status": "not ready"})
            return self._send_json(200, {"status": "ready"})
        if path == "/api":
            return self._send_json(
                200,
                {
                    "service": os.getenv("APP_NAME", "kijani-store-api"),
                    "message": "Kijani Market store API",
                },
            )
        if path == "/api/auth/me":
            user = self._current_user()
            if user is None:
                return self._send_json(401, {"error": "authentication required"})
            return self._send_json(200, {"user": {"username": user["username"]}})
        if path == "/api/products":
            if self._current_user() is None:
                return self._send_json(401, {"error": "authentication required"})
            with state_lock:
                return self._send_json(200, {"products": PRODUCTS})
        if path == "/api/orders":
            if self._current_user() is None:
                return self._send_json(401, {"error": "authentication required"})
            with state_lock:
                return self._send_json(200, {"orders": orders})
        return self._send_json(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/auth/register":
            return self._handle_register()
        if path == "/api/auth/login":
            return self._handle_login()
        if path == "/api/auth/logout":
            return self._handle_logout()
        if path != "/api/orders":
            return self._send_json(404, {"error": "not found"})
        if self._current_user() is None:
            return self._send_json(401, {"error": "authentication required"})

        try:
            request = self._read_json()
            product_id = request["product_id"]
            quantity = request["quantity"]
            if not isinstance(product_id, str) or not isinstance(quantity, int):
                raise ValueError("product_id must be text and quantity an integer")
            if isinstance(quantity, bool) or quantity < 1:
                raise ValueError("quantity must be a positive integer")
        except (KeyError, json.JSONDecodeError, ValueError, TypeError) as error:
            return self._send_json(400, {"error": str(error)})

        with state_lock:
            product = PRODUCTS.get(product_id)
            if product is None:
                return self._send_json(404, {"error": "product not found"})
            if quantity > product["stock"]:
                return self._send_json(409, {"error": "insufficient stock"})

            product["stock"] -= quantity
            order = {
                "id": len(orders) + 1,
                "product_id": product_id,
                "quantity": quantity,
                "total": round(product["price"] * quantity, 2),
            }
            orders.append(order)
        return self._send_json(201, {"order": order})

    def log_message(self, format_string, *args):
        print("%s - %s" % (self.address_string(), format_string % args), flush=True)


def main():
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), StoreHandler)
    print("Serving %s on %s:%s" % (os.getenv("APP_NAME", "kijani-store-api"), host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
