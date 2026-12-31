# Offline stdio bundle review

The source runner uses `src/stdio/server_stdio.py`. The previous ZIP placed the script at its root and attempted to add a root requirements file absent at the reviewed revision. A source checkout could hide the missing path. The candidate builder copies the transport's own pinned requirements, writes a root-relative runner and packages only these two files and the server. It preserves the source runner, the other transport layouts and the historical two-argument release path.

From a checkout with Python 3.11 or later run `bash scripts/build_bundle.sh 0.1.0 stdio --candidate "$new_path"` where `new_path` is an unused directory under a disposable parent. Compare two builds. Review the ZIP digest, tool contract and dependency digest in the sidecar. Retain the approved copy separately. The sidecar alone supplies no publisher authentication. No artifact is promoted, enrolled or published.

## Checks

Run `python -m unittest discover -s tests -p test_packaged_stdio.py -v` or `python -m pytest -q tests/test_packaged_stdio.py`. Six checks use only the standard library and Bash. Two additional checks require explicit local fixtures.

- Set `MATRIX_CATALOG_ROOT` to an offline checkout of [the release identity reader](https://github.com/agent-matrix/catalog/pull/105) at `ba8841eadcf5f145bdf7a93d4df71c4c50277b4d`. The example validates only a proposed key.
- Set `MATRIX_LAB_ROOT` to [the observer checkout](https://github.com/agent-matrix/matrixlab/pull/28) at `636e32ecdaab58a944eb3844515d2562e1c638f2`. Use Linux with user and network namespaces and a clean environment with the stdio dependency pins and FastAPI 0.116.1. The check calls the observer's fixed process launcher and RPC primitives on the extracted entry. It leaves the verifier for the original hello release unchanged. One `hello({})` must produce exactly one text result, `Hello, stdio World!`, followed by clean exit.

The protocol check is local test evidence only. A missing namespace or dependency blocks the paired check. Do not retry without isolation. For rollback discard the disposable output and omit `--candidate`. The original release workflow and prior checksums stay untouched.
