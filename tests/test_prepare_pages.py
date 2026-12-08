"""Exercise the complete Pages build using real gzip streams and release assets."""

import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urljoin, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "prepare_pages.py"
OUTPUT_FILES = {
    ".nojekyll",
    "index.html",
    "mobile.css",
    "mobile.js",
    "Build/UnityLoader.js",
    "Build/WebGL.json",
    "Build/WebGL.data",
    "Build/WebGL.wasm",
    "Build/WebGL.framework.js",
}
ASSETS = {
    "dataUrl": ("WebGL.data.unityweb", "WebGL.data"),
    "wasmCodeUrl": ("WebGL.wasm.code.unityweb", "WebGL.wasm"),
    "wasmFrameworkUrl": ("WebGL.wasm.framework.unityweb", "WebGL.framework.js"),
}


def snapshot(folder):
    result = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                result[path.relative_to(folder).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def run_build(source, output):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--source", str(source), "--output", str(output)],
        capture_output=True,
        text=True,
    )


class PreparePagesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.source = self.folder / "site"
        self.build = self.source / "Build"
        self.output = self.folder / "_public"
        self.build.mkdir(parents=True)
        self.payloads = {
            "WebGL.data.unityweb": b"UnityWebData1.0\0" + bytes(range(256)) * 20,
            "WebGL.wasm.code.unityweb": b"\0asm\1\0\0\0" + bytes(range(256)) * 20,
            "WebGL.wasm.framework.unityweb": b"var UnityModule = function () {};\n",
        }
        for name, payload in self.payloads.items():
            (self.build / name).write_bytes(gzip.compress(payload))
        self.config = {
            "productName": "GMEarnToDie4Recovered",
            "dataUrl": "WebGL.data.unityweb",
            "wasmCodeUrl": "WebGL.wasm.code.unityweb",
            "wasmFrameworkUrl": "WebGL.wasm.framework.unityweb",
            "multithreading": False,
            "graphicsAPI": ["WebGL 2.0", "WebGL 1.0"],
        }
        (self.build / "WebGL.json").write_text(json.dumps(self.config), encoding="utf-8")
        (self.source / "index.html").write_text(
            '<link href="mobile.css"><script src="Build/UnityLoader.js"></script>'
            '<script src="mobile.js"></script><body data-build-url="Build/WebGL.json">',
            encoding="utf-8",
        )
        (self.source / "mobile.css").write_bytes(b"body { margin: 0; }\r\n")
        (self.source / "mobile.js").write_bytes(b"// existing touch controls\r\n")
        (self.build / "UnityLoader.js").write_bytes(b"// existing Unity loader\r\n")

    def assert_build_succeeds(self):
        result = run_build(self.source, self.output)
        self.assertEqual(result.returncode, 0, f"Build failed:\n{result.stderr}")
        return result

    def test_build_decompresses_every_byte_and_only_publishes_required_assets(self):
        # Incidental files (including local notes) must never be published.
        (self.source / "README.md").write_text("private test note", encoding="utf-8")
        self.assert_build_succeeds()
        produced = {
            path.relative_to(self.output).as_posix()
            for path in self.output.rglob("*")
            if path.is_file()
        }
        self.assertEqual(produced, OUTPUT_FILES)
        self.assertEqual((self.output / ".nojekyll").read_bytes(), b"")
        for compressed, expanded in ASSETS.values():
            with self.subTest(asset=expanded):
                self.assertEqual(
                    (self.output / "Build" / expanded).read_bytes(),
                    self.payloads[compressed],
                )

    def test_build_rewrites_config_urls_and_keeps_other_settings(self):
        self.assert_build_succeeds()
        expected = dict(self.config)
        expected.update({key: expanded for key, (_, expanded) in ASSETS.items()})
        self.assertEqual(
            json.loads((self.output / "Build/WebGL.json").read_text(encoding="utf-8")),
            expected,
        )

    def test_build_preserves_source_and_existing_browser_code_bytes(self):
        before = snapshot(self.source)
        self.assert_build_succeeds()
        self.assertEqual(snapshot(self.source), before)
        for relative in ["index.html", "mobile.css", "mobile.js", "Build/UnityLoader.js"]:
            self.assertEqual(
                (self.source / relative).read_bytes(),
                (self.output / relative).read_bytes(),
            )

    def test_truncated_gzip_does_not_replace_an_existing_successful_build(self):
        self.assert_build_succeeds()
        previous = snapshot(self.output)
        asset = self.build / "WebGL.wasm.code.unityweb"
        asset.write_bytes(asset.read_bytes()[:-8])
        result = run_build(self.source, self.output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Pages build failed:", result.stderr)
        self.assertEqual(snapshot(self.output), previous)

    def test_corrupted_gzip_crc_does_not_leave_a_publishable_partial_build(self):
        asset = self.build / "WebGL.data.unityweb"
        content = bytearray(asset.read_bytes())
        content[-8] ^= 0xFF
        asset.write_bytes(content)
        result = run_build(self.source, self.output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CRC check failed", result.stderr)
        self.assertFalse(self.output.exists())

    def test_wrong_uncompressed_asset_headers_are_rejected(self):
        for asset in ["WebGL.data.unityweb", "WebGL.wasm.code.unityweb"]:
            with self.subTest(asset=asset):
                original = (self.build / asset).read_bytes()
                (self.build / asset).write_bytes(gzip.compress(b"wrong-format-content"))
                result = run_build(self.source, self.output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid header", result.stderr)
                self.assertFalse(self.output.exists())
                (self.build / asset).write_bytes(original)

    def test_unexpected_source_url_is_rejected(self):
        self.config["wasmCodeUrl"] = "https://example.invalid/other.wasm"
        (self.build / "WebGL.json").write_text(json.dumps(self.config), encoding="utf-8")
        result = run_build(self.source, self.output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected wasmCodeUrl", result.stderr)
        self.assertFalse(self.output.exists())

    def test_source_output_overlap_is_rejected_without_writing(self):
        before = snapshot(self.source)
        for output in [self.source, self.source / "generated", self.folder]:
            with self.subTest(output=output):
                result = run_build(self.source, output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Source and output must not overlap", result.stderr)
                self.assertEqual(snapshot(self.source), before)

    def test_rebuild_removes_stale_output_files(self):
        self.assert_build_succeeds()
        (self.output / "stale-note.txt").write_text("must not deploy", encoding="utf-8")
        self.assert_build_succeeds()
        self.assertFalse((self.output / "stale-note.txt").exists())

    def test_existing_unrelated_output_is_not_overwritten(self):
        self.output.mkdir()
        (self.output / "existing.txt").write_text("keep", encoding="utf-8")
        before = snapshot(self.output)
        result = run_build(self.source, self.output)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing to replace an unmanaged output directory", result.stderr)
        self.assertEqual(snapshot(self.output), before)

    def test_real_release_is_valid_at_a_repository_subpath(self):
        source = ROOT / "site"
        before = snapshot(source)
        result = run_build(source, self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(snapshot(source), before)
        entry = (self.output / "index.html").read_text(encoding="utf-8")
        references = re.findall(r'(?:src|href|data-build-url)="([^"]+)"', entry)
        for expected in ["mobile.css", "mobile.js", "Build/UnityLoader.js", "Build/WebGL.json"]:
            matches = [reference for reference in references if urlsplit(reference).path == expected]
            self.assertEqual(len(matches), 1, expected)
            parsed = urlsplit(matches[0])
            self.assertEqual((parsed.scheme, parsed.netloc), ("", ""))
            resolved = urljoin("https://example.invalid/repository/", matches[0])
            self.assertEqual(urlsplit(resolved).path, f"/repository/{expected}")
            self.assertTrue((self.output / expected).is_file())
        config = json.loads((self.output / "Build/WebGL.json").read_text(encoding="utf-8"))
        for key, (compressed, expanded) in ASSETS.items():
            self.assertEqual(config[key], expanded)
            resolved = urljoin("https://example.invalid/repository/Build/WebGL.json", config[key])
            self.assertEqual(resolved, f"https://example.invalid/repository/Build/{expanded}")
            self.assertEqual(
                (self.output / "Build" / expanded).read_bytes(),
                gzip.decompress((source / "Build" / compressed).read_bytes()),
            )
        self.assertTrue((self.output / "Build/WebGL.wasm").read_bytes().startswith(b"\0asm\1\0\0\0"))
        self.assertTrue((self.output / "Build/WebGL.data").read_bytes().startswith(b"UnityWebData1.0\0"))
        for path in self.output.rglob("*"):
            if path.is_file():
                self.assertLess(path.stat().st_size, 100 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
