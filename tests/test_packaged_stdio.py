"""Run with python -m pytest or python -m unittest discover -s tests."""
import asyncio
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts import stdio_candidate as candidate


class PackagedStdio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "build"
        self.dest = self.root / "installed"
        self.bundle, self.review = candidate.build("0.1.0", self.out)

    def test_isolated_distribution(self):
        source_entry = json.loads((candidate.ROOT / "src/stdio/runner.json").read_bytes())["entry"]
        entry = candidate.extract(self.bundle, self.review, self.dest)
        self.assertFalse((self.dest / source_entry).exists())
        self.assertEqual(entry, (self.dest / "server_stdio.py").resolve())
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()), sorted(candidate.MEMBERS))
        self.assertEqual(candidate.digest((self.dest / "requirements.txt").read_bytes()),
                         self.review["requirements_digest"])
        self.assertEqual(json.loads(self.bundle.with_suffix(".review.json").read_bytes()), self.review)
        self.assertEqual(self.bundle.with_suffix(".zip.sha256").read_text().strip(),
                         self.review["release"]["artifact_digest"][7:])

    def test_reproducible_cli(self):
        second = self.root / "second"
        subprocess.run(["bash", str(candidate.ROOT / "scripts/build_bundle.sh"),
                        "0.1.0", "stdio", "--candidate", str(second)],
                       cwd=self.root, timeout=10, check=True, capture_output=True)
        self.assertEqual(self.bundle.read_bytes(), (second / self.bundle.name).read_bytes())
        with self.assertRaises(FileExistsError):
            candidate.build("0.1.0", self.out)
        with self.assertRaises(ValueError):
            candidate.build("../other", self.root / "wrong")

    def test_changed_bytes(self):
        self.bundle.write_bytes(self.bundle.read_bytes() + b"x")
        with self.assertRaisesRegex(ValueError, "digest"):
            candidate.extract(self.bundle, self.review, self.dest)
        self.assertFalse(self.dest.exists())

    def test_missing_entry_even_with_new_digest(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("runner.json", candidate.encode(candidate.RUNNER))
        self.bundle.write_bytes(buf.getvalue())
        self.review["release"]["artifact_digest"] = candidate.digest(buf.getvalue())
        with self.assertRaisesRegex(ValueError, "missing entry"):
            candidate.extract(self.bundle, self.review, self.dest)
        self.assertFalse(self.dest.exists())

    def test_changed_approval(self):
        for key in ("entry", "tool", "expected", "requirements_digest"):
            altered = copy.deepcopy(self.review)
            altered[key] = "changed"
            with self.assertRaisesRegex(ValueError, "review"):
                candidate.extract(self.bundle, altered, self.dest)
            self.assertFalse(self.dest.exists())

    def test_changed_schema_and_wrong_result(self):
        ready = {"serverInfo": self.review["server"], "protocolVersion": "2024-11-05",
                 "capabilities": {"tools": {}}}
        listing = {"tools": [{"name": "hello", "inputSchema": {"type": "string"}}]}
        with self.assertRaisesRegex(ValueError, "schema"):
            candidate.check_metadata(ready, listing)
        for result in ({"content": [{"text": "Hello, stdio World!"}]},
                       {"content": [{"type": "text", "text": "Hello"}]},
                       {"isError": True, "content": candidate.EXPECTED}):
            with self.assertRaisesRegex(ValueError, "result"):
                candidate.check_response(result)

    @unittest.skipUnless(os.getenv("MATRIX_CATALOG_ROOT"), "requires reviewed catalog checkout")
    def test_release_identity_only(self):
        sys.path.insert(0, str(Path(os.environ["MATRIX_CATALOG_ROOT"]) / "scripts"))
        self.addCleanup(sys.path.pop, 0)
        from maintained_overlay import release_key
        self.assertEqual(release_key(self.review["release"]), (
            "io.github.agent-matrix", "mcp-template", "0.1.0", "stdio",
            candidate.digest(self.bundle.read_bytes()),
        ))

    @unittest.skipUnless(os.getenv("MATRIX_LAB_ROOT"), "requires reviewed MatrixLab and unshare")
    def test_matrixlab_exchange(self):
        sys.path.insert(0, str(Path(os.environ["MATRIX_LAB_ROOT"]) / "hf"))
        self.addCleanup(sys.path.pop, 0)
        from app import hello_oracle as bridge
        entry = candidate.extract(self.bundle, self.review, self.dest)
        self.assertEqual(entry.name, "server_stdio.py")
        self.assertNotIn(candidate.ROOT, entry.parents)

        async def exchange():
            # Only the existing fixed Linux namespace launch. No shell, home, PYTHONPATH
            # or import of the server in the test process. Keep the public oracle pinned.
            proc = await bridge._start(entry.parent)
            try:
                session = bridge.lab.Session(
                    id="template-local", entity_id="mcp-template", workdir=entry.parent,
                    start_command="local-template", install_command=None, process=proc,
                )
                ready = await bridge._request(session, "initialize", {
                    "protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "template-check", "version": "1.0"},
                })
                await bridge.lab._send_json(proc, {
                    "jsonrpc": "2.0", "method": "notifications/initialized", "params": {},
                })
                listing = await bridge._request(session, "tools/list", {})
                candidate.check_metadata(ready, listing)
                result = await bridge._request(session, "tools/call", {"name": "hello", "arguments": {}})
                candidate.check_response(result)
                proc.stdin.close()
                self.assertEqual(await proc.stdout.readline(), b"")
                self.assertEqual(await proc.wait(), 0)
            finally:
                if proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                await proc.communicate()

        asyncio.run(asyncio.wait_for(exchange(), timeout=20))
