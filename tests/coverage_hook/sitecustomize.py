"""Collect real CLI subprocess coverage when explicitly enabled by test.sh."""
import os

if os.environ.get('COVERAGE_PROCESS_START'):
    import coverage
    coverage.process_startup()
