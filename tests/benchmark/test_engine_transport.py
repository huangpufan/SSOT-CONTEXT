"""Offline unit tests for engine.codex_transport_overrides()."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import engine


class CodexTransportOverridesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='/tmp')
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_forwards_only_endpoint_urls_and_supports_py310_fallback(self):
        empty_home = self.root / 'codex-empty'
        empty_home.mkdir()
        self.assertEqual(engine.codex_transport_overrides({'CODEX_HOME': str(empty_home)}), [])

        cfg_home = self.root / 'codex-cfg'
        cfg_home.mkdir()
        (cfg_home / 'config.toml').write_text(
            'openai_base_url = "http://127.0.0.1:9999/backend-api/codex"\n'
            'model = "should-not-forward"\n'
            '[mcp_servers.evil]\ncommand = "nope"\n',
            encoding='utf-8',
        )
        self.assertEqual(
            engine.codex_transport_overrides({'CODEX_HOME': str(cfg_home)}),
            ['-c', 'openai_base_url="http://127.0.0.1:9999/backend-api/codex"'],
        )
        with patch.dict(os.environ, {'CODEX_HOME': str(cfg_home)}):
            self.assertEqual(
                engine.codex_transport_overrides(),
                ['-c', 'openai_base_url="http://127.0.0.1:9999/backend-api/codex"'],
            )
        self.assertEqual(
            engine._parse_top_level_toml_strings(
                'openai_base_url = "http://127.0.0.1:9999/v1" # inline comment\n'
                "chatgpt_base_url = 'https://proxy.example/chatgpt'\n"
                '[nested]\nopenai_base_url = "http://ignored.example"\n',
                ('openai_base_url', 'chatgpt_base_url'),
            ),
            {
                'openai_base_url': 'http://127.0.0.1:9999/v1',
                'chatgpt_base_url': 'https://proxy.example/chatgpt',
            },
        )
        (cfg_home / 'config.toml').write_text('not valid = [toml', encoding='utf-8')
        self.assertEqual(engine.codex_transport_overrides({'CODEX_HOME': str(cfg_home)}), [])


if __name__ == '__main__':
    unittest.main()
