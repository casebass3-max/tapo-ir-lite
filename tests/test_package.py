"""Dependency-free packaging and safety-boundary checks."""
from __future__ import annotations

import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "tapo_ir_lite"


class PackageTests(unittest.TestCase):
    """Keep metadata aligned and the send-only boundary enforced."""

    def test_versions_match(self) -> None:
        manifest = json.loads((INTEGRATION / "manifest.json").read_text())
        const_text = (INTEGRATION / "const.py").read_text()
        const_version = re.search(
            r'INTEGRATION_VERSION: Final = "([^"]+)"', const_text
        )
        self.assertIsNotNone(const_version)
        self.assertEqual(manifest["version"], const_version.group(1))
        self.assertEqual(manifest["domain"], "tapo_ir_lite")

    def test_no_third_party_requirements(self) -> None:
        manifest = json.loads((INTEGRATION / "manifest.json").read_text())
        self.assertEqual(manifest["requirements"], [])
        for source in INTEGRATION.glob("*.py"):
            with self.subTest(source=source.name):
                self.assertNotIn("plugp100", source.read_text())

    def test_english_translation_matches_source(self) -> None:
        strings = json.loads((INTEGRATION / "strings.json").read_text())
        english = json.loads(
            (INTEGRATION / "translations" / "en.json").read_text()
        )
        self.assertEqual(strings, english)

    def test_no_management_or_network_code(self) -> None:
        """Hub-mutating methods, websocket APIs and HTTP clients stay out."""
        forbidden = (
            "addIrRemoteDevice",
            "setKeyInfo",
            "deleteRemote",
            "setDeviceInfo",
            "startIrReceiveMode",
            "websocket_api",
            "add_extra_js_url",
            "async_register_static_paths",
        )
        for source in INTEGRATION.glob("*.py"):
            text = source.read_text()
            for word in forbidden:
                with self.subTest(source=source.name, word=word):
                    self.assertNotIn(word, text)
            network_import = re.search(
                r"^\s*(?:import|from)\s+(?:aiohttp|requests|urllib|http\.client"
                r"|socket|subprocess)\b",
                text,
                re.MULTILINE,
            )
            with self.subTest(source=source.name, check="network imports"):
                self.assertIsNone(network_import)

    def test_license_keeps_original_notice(self) -> None:
        self.assertIn("Loadst0ne", (ROOT / "LICENSE").read_text())


if __name__ == "__main__":
    unittest.main()
