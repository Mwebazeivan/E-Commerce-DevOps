import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from app.main import PRODUCTS, StoreHandler, orders, state_lock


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

    def request(self, method, path, payload=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        body = json.dumps(payload) if payload is not None else None
        headers = {"Content-Type": "application/json"} if body else {}
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def test_health_and_product_catalog(self):
        self.assertEqual(self.request("GET", "/healthz")[0], 200)
        status, body = self.request("GET", "/api/products")
        self.assertEqual(status, 200)
        self.assertIn("coffee", body["products"])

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
