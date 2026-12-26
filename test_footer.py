import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import footer


class FooterTests(unittest.TestCase):
    def snapshot(self, columns):
        state = {
            "thread": {
                "model": {"id": "gpt-5.6-sol", "reasoning_level": "high"},
                "name": "修复搜索分页",
                "usage": {
                    "context": {"used_percentage": 92},
                    "total": {
                        "total_input_tokens": 1000,
                        "cache_read_input_tokens": 946,
                        "output_tokens": 280,
                    },
                },
            },
            "account": {"rate_limits": [{
                "limit_id": "codex",
                "primary_limit": {"window_minutes": 300, "used_percent": 18, "resets_at": 8200},
                "secondary_limit": {"window_minutes": 10080, "used_percent": 35, "resets_at": 87400},
            }]},
        }
        with patch.object(footer, "columns", return_value=columns), patch.object(footer.time, "time", return_value=1000):
            nodes = footer.render(state)["children"]
        return {n["children"][0]: n["props"]["color"] for n in nodes if n["type"] == "text"}

    def test_wide(self):
        fields = self.snapshot(140)
        self.assertEqual(fields["◉92%"], "red")
        self.assertIn("│ 修复搜索分页", fields)
        self.assertIn("⚡94.6%", fields)
        self.assertIn("Σ1.28k", fields)
        self.assertIn("◷5h82% 2h00m", fields)
        self.assertIn("▣7d65% 1d0h", fields)

    def test_compact(self):
        for columns in (60, 80):
            fields = self.snapshot(columns)
            self.assertIn("◷5h82%", fields)
            self.assertIn("▣7d65%", fields)
            self.assertNotIn("│ 修复搜索分页", fields)
            self.assertLessEqual(footer.width(" ".join(fields)), columns)

    def test_expired_limit(self):
        self.assertEqual(footer.remaining({"used_percent": 90, "resets_at": 10}, 11), (None, ""))

    def test_stdio_without_usage(self):
        requests = [("initialize", {}), ("tools/list", {}), ("resources/read", {"uri": footer.URI})]
        data = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n"
                       for i, (method, params) in enumerate(requests))
        output = subprocess.check_output([sys.executable, "-I", footer.__file__], input=data, text=True)
        init, tools, result = [json.loads(line)["result"] for line in output.splitlines()]
        self.assertIn("resources", init["capabilities"])
        self.assertEqual(tools["tools"][0]["name"], "statusline")
        tree = json.loads(result["contents"][0]["text"])
        self.assertIn({"type": "spacer"}, tree["children"])
        self.assertIn("◷5h—", str(tree))
