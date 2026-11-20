#!/usr/bin/env bash
set -Eeuo pipefail
tool_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd -- "$tool_root"
./install-deps.sh
export PYTHONUTF8=1
export EXAM_TOOLCHAIN_ROOT="$tool_root"
export COVERAGE_PROCESS_START="$tool_root/.coveragerc"
export PYTHONPATH="$tool_root/tests/coverage_hook:$tool_root:${PYTHONPATH:-}"
python3 -m coverage erase
python3 -m coverage run -m unittest discover -s tests -p 'test_*.py' -v
python3 -m coverage combine
python3 -m coverage report --fail-under=80
./build.sh
