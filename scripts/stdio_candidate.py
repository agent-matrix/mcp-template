"""Build and check the isolated stdio fixture. No install or release access."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = "server_stdio.py"
MEMBERS = (ENTRY, "runner.json", "requirements.txt")
MAX_BYTES = 256 * 1024
SCHEMA = {"type": "object", "properties": {}, "required": []}
EXPECTED = [{"type": "text", "text": "Hello, stdio World!"}]
RUNNER = {
    "schema_version": 1,
    "type": "python",
    "transport": "stdio",
    "entry": ENTRY,
    "python": {"venv": ".venv", "requirements": ["-r", "requirements.txt"]},
}


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def contract(version, archive, lock):
    return {
        "schema": "matrix.template.stdio/v1",
        "release": {
            "publisher": "io.github.agent-matrix",
            "product_id": "mcp-template",
            "version": version,
            "transport": "stdio",
            "artifact_digest": digest(archive),
        },
        "entry": ENTRY,
        "requirements_digest": digest(lock),
        "server": {"name": "template-stdio", "version": version},
        "tool": {"name": "hello", "inputSchema": SCHEMA, "arguments": {}},
        "expected": EXPECTED,
    }


def build(version: str, output: Path):
    # The server reports this version during initialize. A new fixture requires review.
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if version != "0.1.0" or version != metadata["tool"]["poetry"]["version"]:
        raise ValueError("unreviewed template version")
    source = ROOT / "src" / "stdio"
    if any((source / name).is_symlink() for name in MEMBERS):
        raise ValueError("unexpected symlink")
    files = {name: (source / name).read_bytes() for name in MEMBERS}
    runner = json.loads(files["runner.json"])
    if runner != {**RUNNER, "entry": "src/stdio/" + ENTRY}:
        raise ValueError("source runner changed")
    files["runner.json"] = encode(RUNNER)
    lock = files["requirements.txt"]
    if not lock or not all(re.fullmatch(rb"[\w.-]+==[\w.+-]+", line) for line in lock.splitlines()):
        raise ValueError("expected exact dependency pins")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in MEMBERS:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name])
    data = buffer.getvalue()
    if len(data) > MAX_BYTES:
        raise ValueError("oversized template")
    review = contract(version, data, lock)
    output.mkdir(mode=0o700, exist_ok=False)
    bundle = output / f"mcp-template-stdio-{version}.zip"
    bundle.write_bytes(data)
    bundle.with_suffix(".zip.sha256").write_text(digest(data)[7:] + "\n", encoding="ascii")
    bundle.with_suffix(".review.json").write_bytes(encode(review))
    return bundle, review


def extract(bundle: Path, approved: dict, directory: Path) -> Path:
    """The reviewer supplies the approved contract separately from the ZIP."""
    with bundle.open("rb") as src:
        data = src.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or approved["release"]["artifact_digest"] != digest(data):
        raise ValueError("archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.namelist() != list(MEMBERS) or any(
            row.compress_type != zipfile.ZIP_STORED
            or row.external_attr >> 16 != 0o100644
            or row.file_size > MAX_BYTES
            for row in archive.infolist()
        ):
            raise ValueError("missing entry or unexpected member")
        files = {name: archive.read(name) for name in MEMBERS}
    expected = contract("0.1.0", data, files["requirements.txt"])
    if encode(approved) != encode(expected) or files["runner.json"] != encode(RUNNER):
        raise ValueError("review or runner changed")
    directory.mkdir(mode=0o700, exist_ok=False)
    for name in MEMBERS:
        (directory / name).write_bytes(files[name])
    # SDK legacy Python runner paths are relative to the installed directory.
    entry = (directory / json.loads(files["runner.json"])["entry"]).resolve(strict=True)
    if entry.parent != directory.resolve() or not entry.is_file():
        raise ValueError("missing installed entry")
    return entry


def check_metadata(ready, listing):
    if (ready.get("protocolVersion") != "2024-11-05"
            or ready.get("serverInfo") != {"name": "template-stdio", "version": "0.1.0"}
            or not isinstance(ready.get("capabilities", {}).get("tools"), dict)):
        raise ValueError("unexpected server")
    tools = listing.get("tools")
    if (not isinstance(tools, list) or len(tools) != 1 or listing.get("nextCursor") is not None
            or tools[0].get("name") != "hello" or tools[0].get("inputSchema") != SCHEMA):
        raise ValueError("unexpected tool schema")


def check_response(result):
    if (result.get("isError", False) is not False or "structuredContent" in result
            or result.get("content") != EXPECTED):
        raise ValueError("unexpected hello result")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(build(args.version, args.output)[0])
