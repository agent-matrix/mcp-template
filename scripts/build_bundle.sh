#!/usr/bin/env bash
set -euo pipefail

# --- A generic packager for any server type ---
# Usage: ./scripts/build_bundle.sh <version> <type>
# Example: ./scripts/build_bundle.sh 0.1.0 sse

VER="${1:-}"
TYPE="${2:-}" # 'sse', 'stdio', etc.

if [[ -z "$VER" || -z "$TYPE" ]]; then
  echo "Usage: $0 <version> <type>"
  exit 1
fi

# Build an isolated stdio candidate without touching any published checksum.
# The historical two-argument release path and other transports are independent.
if [[ "$TYPE" == "stdio" && "${3:-}" == "--candidate" && $# == 4 ]]; then
    exec python3 "$(dirname "$0")/stdio_candidate.py" "$VER" "$4"
fi
if [[ $# != 2 ]]; then
    echo "Usage: $0 <version> <type> [--candidate <new-directory> (stdio only)]" >&2
    exit 2
fi

SRC_DIR="src/${TYPE}"
if [[ ! -d "$SRC_DIR" ]]; then
    echo "Error: Source directory ${SRC_DIR} not found."
    exit 1
fi

# Output files will be namespaced by type
OUT_NAME="mcp-template-${TYPE}-${VER}"
OUT_FILE="dist/${OUT_NAME}.zip"
SHA_FILE="dist/${OUT_NAME}.zip.sha256"

mkdir -p dist
rm -f "$OUT_FILE" "$SHA_FILE"

# Package everything inside the source directory (server, runner.json, etc.)
# along with the shared requirements.txt from the root.
(cd "$SRC_DIR" && zip -9 -q -r "../../${OUT_FILE}" .)
zip -9 -q -j "$OUT_FILE" requirements.txt

echo "✅ Packaged bundle: ${OUT_FILE}"

# Universal SHA256 calculation
if command -v shasum >/dev/null 2>&1; then
  SHASUM="$(shasum -a 256 "$OUT_FILE" | awk '{print $1}')"
elif command -v sha256sum >/dev/null 2>&1; then
  SHASUM="$(sha256sum "$OUT_FILE" | awk '{print $1}')"
else
  # Fallback to Python for cross-platform compatibility
  SHASUM=$(python3 -c "import hashlib; print(hashlib.sha256(open('$OUT_FILE', 'rb').read()).hexdigest())")
fi

echo "${SHASUM}" > "$SHA_FILE"
echo "✅ SHA256: ${SHASUM}"