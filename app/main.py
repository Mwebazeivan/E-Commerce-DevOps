#!/usr/bin/env python3
"""Small standard-library HTTP API for an e-commerce deployment exercise."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlparse


PRODUCTS = {
    "coffee": {"name": "Roasted Coffee", "price": 12.5, "stock": 20},
    "tea": {"name": "Green Tea", "price": 8.0, "stock": 15},
    "mug": {"name": "Ceramic Mug", "price": 6.25, "stock": 30},
}
orders = []
state_lock = Lock()


class StoreHandler(BaseHTTPRequestHandler):
    server_version = "KijaniStore/1.0"

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/healthz", "/readyz"):
            return self._send_json(200, {"status": "ok"})
        if path == "/":
            return self._send_json(
                200,
                {
                    "service": os.getenv("APP_NAME", "kijani-store-api"),
                    "message": "Kijani Market store API",
                },
            )
        if path == "/api/products":
            with state_lock:
                return self._send_json(200, {"products": PRODUCTS})
        if path == "/api/orders":
            with state_lock:
                return self._send_json(200, {"orders": orders})
        return self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/orders":
            return self._send_json(404, {"error": "not found"})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                raise ValueError("request body must be between 1 and 4096 bytes")
            request = json.loads(self.rfile.read(length))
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
