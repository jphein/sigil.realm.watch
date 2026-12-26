"""The JS suite's runner is stated truthfully: js/handler.test.js imports `bun:test`, which node cannot resolve, so a
comment offering `node --test` as an alternative sent a host without bun to a "Cannot find module 'bun:test'" failure
(found while closing #21). The file must not promise node unless it stops importing bun:test, and package.json carries
the one command that runs it.

Run: python3 -m unittest discover -s python/tests
"""
import json
import os
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class JsTestRunnerTests(unittest.TestCase):
    def test_header_does_not_offer_node_while_the_file_needs_bun(self):
        src = read("js", "handler.test.js")
        if "bun:test" in src:
            self.assertNotIn("node --test", src, "handler.test.js imports bun:test but says node --test works")

    def test_package_json_has_the_test_command(self):
        scripts = json.loads(read("js", "package.json")).get("scripts", {})
        self.assertEqual(scripts.get("test"), "bun test handler.test.js")


if __name__ == "__main__":
    unittest.main()
