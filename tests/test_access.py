"""Who may use Relais: networks, host names and origins."""

import dataclasses
import ipaddress
import unittest

from helpers import ServerTestCase


class AccessTest(ServerTestCase):
    def test_cross_site_post_refused(self):
        self.assertEqual(self.request("POST", "/clear", headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/clear", headers={"Origin": "null"})[0], 403)
        same = {"Origin": self.base}
        self.assertEqual(self.request("POST", "/clip", b"ok", headers=same)[0], 200)

    def test_unknown_host_refused(self):
        self.assertEqual(self.request("GET", "/api", headers={"Host": "rebind.evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "localhost:789"})[0], 200)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "192.168.1.20:789"})[0], 200)
        self.assertEqual(self.request("GET", "/api", headers={"Host": "[::1]:789"})[0], 200)

    def test_network_restriction(self):
        config = self.server.config
        self.server.config = dataclasses.replace(config, allowed_networks=(ipaddress.ip_network("10.0.0.0/8"),))
        self.assertEqual(self.request("GET", "/api")[0], 403)
        self.server.config = dataclasses.replace(config, allowed_networks=None)
        self.assertEqual(self.request("GET", "/api")[0], 200)

    def test_unknown_routes(self):
        self.assertEqual(self.request("GET", "/nope")[0], 404)
        self.assertEqual(self.request("POST", "/nope", b"")[0], 404)


if __name__ == "__main__":
    unittest.main()
